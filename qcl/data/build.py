"""Build a roll-adjusted continuous series from per-contract daily data.

Rules
-----
1. Every calendar day, the main contract is the one with the largest open
   interest among contracts that are still liquid (volume > 0) and at least
   10 days away from expiry.
2. When the main contract changes, we switch at the next trading day's open.
3. Prices are ratio-adjusted backwards: at each roll, all history before the
   roll is multiplied by ``new_close / old_close`` measured on the previous
   trading day, so the adjusted series is continuous across the roll.
4. Every roll is written to a roll ledger for audit.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..products import PRODUCTS, Product
from .sina import fetch_product


def _expiry(code: str) -> pd.Timestamp | None:
    try:
        year = 2000 + int(code[-4:-2])
        month = int(code[-2:])
        return pd.Timestamp(year=year, month=month, day=15)
    except (ValueError, TypeError):
        return None


def _segments(main: pd.Series) -> list[dict]:
    series = main.dropna()
    if series.empty:
        return []
    block = (series != series.shift()).cumsum()
    out: list[dict] = []
    for _, chunk in series.groupby(block):
        out.append(
            {
                "start": chunk.index[0],
                "end": chunk.index[-1],
                "contract": str(chunk.iloc[0]),
            }
        )
    return out


def build_product(product: Product, cache_dir, start: str = "2019-07-01") -> dict:
    data = fetch_product(product.code, cache_dir)
    if not data:
        raise RuntimeError(f"no contract data for {product.code}")

    long = pd.concat(data.values(), ignore_index=True)
    close = long.pivot_table(index="date", columns="contract", values="close")
    open_ = long.pivot_table(index="date", columns="contract", values="open")
    high = long.pivot_table(index="date", columns="contract", values="high")
    low = long.pivot_table(index="date", columns="contract", values="low")
    volume = long.pivot_table(index="date", columns="contract", values="volume")
    oi = long.pivot_table(index="date", columns="contract", values="oi")

    dates = close.index.sort_values()
    close, open_, high, low = (x.reindex(dates) for x in (close, open_, high, low))
    volume, oi = volume.reindex(dates), oi.reindex(dates)

    expiry = {c: _expiry(c) for c in close.columns}
    eligible = pd.DataFrame(False, index=dates, columns=close.columns)
    for code in close.columns:
        exp = expiry[code]
        if exp is None:
            continue
        eligible[code] = (
            (oi[code] > 0)
            & (volume[code] > 0)
            & close[code].notna()
            & (dates <= exp - pd.Timedelta(days=10))
        )

    has_main = eligible.any(axis=1)
    masked = oi.where(eligible)
    main = pd.Series(pd.NA, index=dates, dtype="object")
    main.loc[has_main] = masked.loc[has_main].idxmax(axis=1).values

    segs = _segments(main)
    if not segs:
        raise RuntimeError(f"no main contract resolved for {product.code}")

    # --- ratio adjustment (backwards) -------------------------------------
    adj = pd.Series(1.0, index=dates)
    rolls: list[dict] = []
    for k in range(len(segs) - 1, 0, -1):
        new_seg, old_seg = segs[k], segs[k - 1]
        prev_dates = dates[dates < new_seg["start"]]
        if prev_dates.empty:
            continue
        prev_day = prev_dates[-1]
        old_close = close[old_seg["contract"]].loc[:prev_day].dropna()
        new_close = close[new_seg["contract"]].loc[:prev_day].dropna()
        if old_close.empty or new_close.empty:
            continue
        p_old, p_new = float(old_close.iloc[-1]), float(new_close.iloc[-1])
        ratio = p_new / p_old if p_old else 1.0
        adj.loc[dates < new_seg["start"]] *= ratio
        rolls.append(
            {
                "product": product.code,
                "date": new_seg["start"].date().isoformat(),
                "old_contract": old_seg["contract"],
                "new_contract": new_seg["contract"],
                "old_close": round(p_old, 6),
                "new_close": round(p_new, 6),
                "ratio": round(ratio, 10),
            }
        )
    rolls.sort(key=lambda r: r["date"])

    # --- main-contract raw series -----------------------------------------
    main_codes = main.values
    col_index = close.columns.get_indexer(main_codes)
    rows = np.arange(len(dates))

    def main_series(frame: pd.DataFrame) -> np.ndarray:
        values = frame.to_numpy(dtype=float)[rows, col_index]
        return values

    out = pd.DataFrame(
        {
            "date": dates,
            "open": main_series(open_) * adj.to_numpy(),
            "high": main_series(high) * adj.to_numpy(),
            "low": main_series(low) * adj.to_numpy(),
            "close": main_series(close) * adj.to_numpy(),
            "volume": main_series(volume),
            "oi": main_series(oi),
            "main_contract": [str(x) if x is not pd.NA else "" for x in main_codes],
            "adj_factor": adj.to_numpy(),
        }
    ).dropna(subset=["close"])

    if len(out) < 100:
        raise RuntimeError(f"too few rows for {product.code}: {len(out)}")

    out = out.set_index("date").sort_index()

    # Contracts before mid-2019 are only partially retained by the source, so
    # the main contract there would be a far-month proxy.  Trim to the region
    # where the true main contract is observable.
    out = out.loc[start:]
    rolls = [r for r in rolls if r["date"] >= start]

    ret = out["close"].pct_change()
    quality = {
        "product": product.code,
        "rows": int(len(out)),
        "first": out.index[0].date().isoformat(),
        "last": out.index[-1].date().isoformat(),
        "rolls": len(rolls),
        "zero_volume_days": int((out["volume"].fillna(0) <= 0).sum()),
        "missing_business_days": int(
            len(pd.bdate_range(out.index[0], out.index[-1])) - len(out)
        ),
        "max_abs_daily_return": round(float(ret.abs().max()), 6),
        "nan_rows": int(out.isna().any(axis=1).sum()),
    }
    return {"frame": out, "rolls": rolls, "quality": quality}
