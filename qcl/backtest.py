"""Vectorised-ish daily backtest engine.

Conventions (documented so the audit page can show them):

* Signals are computed on close of day ``t`` using data up to ``t`` only.
* Trades execute at the open of ``t+1``.
* PnL is measured open-to-open: a position entered at open ``t`` earns
  ``open(t+1)/open(t) - 1``.
* Between weekly rebalances target weights are held constant (a simplification
  that slightly overstates rebalancing; it is disclosed in the report).
* Costs are charged at rebalance: commission in bps of notional plus one tick
  of slippage, both one-way, applied to the traded notional.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .factors import composite_score, factor_panel
from .products import PRODUCTS


@dataclass
class BacktestConfig:
    start: str = "2019-07-01"
    end: str = "2026-12-31"
    top_n: int = 2
    target_vol: float = 0.10
    max_gross: float = 2.0
    max_weight: float = 0.60
    vol_lookback: int = 60
    min_history: int = 61
    is_end: str = "2023-12-31"
    rebalance: str = "M"  # "W" weekly, "M" monthly
    allow_short: bool = False
    factor_weights: dict[str, float] = field(
        default_factory=lambda: {"mom60": 0.5, "mom20": 0.25, "ma60": 0.25}
    )
    lookbacks: dict[str, int] = field(
        default_factory=lambda: {"long": 60, "short": 20, "ma": 60}
    )


def config_from_spec(spec: dict) -> BacktestConfig:
    portfolio = spec.get("portfolio", {})
    sample = spec.get("sample", {})
    return BacktestConfig(
        start=sample.get("start", "2019-07-01"),
        end=sample.get("end", "2026-12-31"),
        is_end=sample.get("is_end", "2023-12-31"),
        top_n=int(portfolio.get("top_n", 2)),
        target_vol=float(portfolio.get("target_vol", 0.10)),
        max_gross=float(portfolio.get("max_gross", 2.0)),
        max_weight=float(portfolio.get("max_weight", 0.60)),
        rebalance=str(portfolio.get("rebalance", "M")),
        allow_short=bool(portfolio.get("allow_short", False)),
        factor_weights=dict(spec.get("factors", {})),
        lookbacks=dict(spec.get("lookbacks", {})),
    )


def load_snapshot(snapshot_dir: Path) -> dict[str, pd.DataFrame]:
    panel: dict[str, pd.DataFrame] = {}
    for code in PRODUCTS:
        path = snapshot_dir / f"{code}.csv.gz"
        if not path.exists():
            raise FileNotFoundError(path)
        frame = pd.read_csv(path, parse_dates=["date"]).set_index("date").sort_index()
        panel[code] = frame
    return panel


def _wide(panel: dict[str, pd.DataFrame], column: str) -> pd.DataFrame:
    return pd.DataFrame({code: frame[column] for code, frame in panel.items()}).sort_index()


def _rebalance_dates(dates: pd.DatetimeIndex, freq: str = "W") -> set[pd.Timestamp]:
    """First trading day of each ISO week, or of each calendar month."""
    seen: set[tuple[int, int]] = set()
    out: set[pd.Timestamp] = set()
    for date in dates:
        if freq == "M":
            key = (date.year, date.month)
        else:
            key = (date.isocalendar().year, date.isocalendar().week)
        if key not in seen:
            seen.add(key)
            out.add(date)
    return out


def _target_weights(
    score_row: pd.Series,
    vol_row: pd.Series,
    hist_ret: pd.DataFrame,
    cfg: BacktestConfig,
) -> tuple[pd.Series, dict]:
    valid = score_row.dropna()
    vol = vol_row.reindex(valid.index)
    keep = vol.replace(0.0, np.nan).dropna().index
    valid = valid.reindex(keep)
    vol = vol.reindex(keep)
    if len(valid) < 2 * cfg.top_n:
        return pd.Series(dtype=float), {"skipped": True}

    ranked = valid.sort_values()
    shorts = ranked.index[: cfg.top_n]
    longs = ranked.index[-cfg.top_n :]

    weights = pd.Series(0.0, index=valid.index)
    inv_long = 1.0 / vol[longs]
    inv_short = 1.0 / vol[shorts]
    if cfg.allow_short:
        weights[longs] = 0.5 * inv_long / inv_long.sum()
        weights[shorts] = -0.5 * inv_short / inv_short.sum()
    else:
        weights[longs] = inv_long / inv_long.sum()

    hist = hist_ret.reindex(columns=weights.index).tail(cfg.vol_lookback).dropna()
    ex_ante = np.nan
    if len(hist) >= 20:
        cov = hist.cov().to_numpy() * 252.0
        var = float(weights.to_numpy() @ cov @ weights.to_numpy())
        ex_ante = float(np.sqrt(max(var, 0.0)))
    scale = 1.0 if not np.isfinite(ex_ante) or ex_ante <= 0 else cfg.target_vol / ex_ante
    scale = float(np.clip(scale, 0.2, 2.0))
    weights = weights * scale

    weights = weights.clip(-cfg.max_weight, cfg.max_weight)
    gross = float(weights.abs().sum())
    if gross > cfg.max_gross and gross > 0:
        weights = weights * (cfg.max_gross / gross)

    info = {
        "skipped": False,
        "longs": list(longs),
        "shorts": list(shorts),
        "ex_ante_vol": ex_ante,
        "scale": scale,
        "gross": float(weights.abs().sum()),
    }
    return weights, info


def run_backtest(
    panel: dict[str, pd.DataFrame],
    cfg: BacktestConfig | None = None,
    score_override: pd.DataFrame | None = None,
) -> dict:
    cfg = cfg or BacktestConfig()
    codes = list(panel)

    close = _wide(panel, "close").loc[cfg.start : cfg.end]
    open_ = _wide(panel, "open").loc[cfg.start : cfg.end]
    close = close.ffill(limit=3)
    open_ = open_.ffill(limit=3)

    usable = close.notna().all(axis=1) & open_.notna().all(axis=1)
    close, open_ = close[usable], open_[usable]

    dates = close.index
    if len(dates) < cfg.min_history + 5:
        raise ValueError(f"not enough history: {len(dates)} rows")

    factors = factor_panel(close, cfg.lookbacks)
    score = (
        score_override
        if score_override is not None
        else composite_score(close, cfg.factor_weights, cfg.lookbacks)
    )
    vol = factors["vol20"]
    ret = open_.pct_change()

    rebal = _rebalance_dates(dates, cfg.rebalance)

    equity = [1.0]
    weights_hist: dict[pd.Timestamp, pd.Series] = {}
    contrib = pd.DataFrame(0.0, index=dates, columns=codes)
    trades: list[dict] = []
    current = pd.Series(0.0, index=codes)
    total_turnover = 0.0

    fee = pd.Series({c: PRODUCTS[c].fee_bps for c in codes})
    tick = pd.Series({c: PRODUCTS[c].tick for c in codes})

    for i in range(len(dates) - 1):
        date = dates[i]
        if date in rebal and i >= cfg.min_history:
            signal_date = dates[i - 1]
            score_row = score.loc[signal_date]
            vol_row = vol.loc[signal_date]
            hist = ret.loc[:signal_date]
            target, info = _target_weights(score_row, vol_row, hist, cfg)
            if not target.empty:
                target = target.reindex(codes).fillna(0.0)
                delta = target - current
                slip_bps = (tick / open_.loc[date]).replace([np.inf, -np.inf], np.nan).fillna(0.0) * 1e4
                cost_rate = float((delta.abs() * (fee + slip_bps)).sum() / 1e4)
                equity[-1] *= 1.0 - cost_rate
                total_turnover += float(delta.abs().sum())
                trades.append(
                    {
                        "date": date,
                        "turnover": float(delta.abs().sum()),
                        "cost_bps": cost_rate * 1e4,
                        "gross": info["gross"],
                        "longs": ",".join(info["longs"]),
                        "shorts": ",".join(info["shorts"]),
                    }
                )
                current = target
                weights_hist[date] = target
        current = current.fillna(0.0)
        next_ret = (open_.iloc[i + 1] / open_.iloc[i] - 1.0).fillna(0.0)
        port_ret = float((current * next_ret).sum())
        contrib.loc[dates[i + 1]] = (current * next_ret).values
        equity.append(equity[-1] * (1.0 + port_ret))

    equity_s = pd.Series(equity, index=dates, name="equity")
    weights_df = pd.DataFrame(weights_hist).T.reindex(dates).ffill().fillna(0.0)

    bench_ret = ret.mean(axis=1).fillna(0.0)
    bench_equity = (1.0 + bench_ret).cumprod()

    metrics = compute_metrics(equity_s)
    split = pd.Timestamp(cfg.is_end)
    metrics["in_sample"] = compute_metrics(equity_s.loc[:split])
    metrics["out_of_sample"] = compute_metrics(equity_s.loc[split:])
    metrics["turnover_annual"] = total_turnover / max(len(dates) / 252.0, 1e-9)
    metrics["avg_gross"] = float(weights_df.abs().sum(axis=1).mean())
    metrics["benchmark"] = compute_metrics(bench_equity)

    return {
        "equity": equity_s,
        "benchmark": bench_equity,
        "weights": weights_df,
        "contrib": contrib,
        "trades": pd.DataFrame(trades),
        "metrics": metrics,
        "score": score,
        "config": cfg,
    }


def compute_metrics(equity: pd.Series) -> dict:
    if len(equity) < 3:
        return {}
    ret = equity.pct_change().dropna()
    years = len(ret) / 252.0
    total = float(equity.iloc[-1] / equity.iloc[0] - 1.0)
    cagr = float((equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0) if years > 0 else np.nan
    vol = float(ret.std() * np.sqrt(252.0))
    sharpe = float(ret.mean() / ret.std() * np.sqrt(252.0)) if ret.std() > 0 else np.nan
    downside = ret[ret < 0]
    sortino = (
        float(ret.mean() * 252.0 / (downside.std() * np.sqrt(252.0)))
        if len(downside) > 1 and downside.std() > 0
        else np.nan
    )
    drawdown = equity / equity.cummax() - 1.0
    max_dd = float(drawdown.min())
    calmar = float(cagr / abs(max_dd)) if max_dd < 0 else np.nan

    year_end = equity.resample("YE").last()
    yearly = year_end.pct_change()
    if len(year_end) > 0:
        yearly.iloc[0] = year_end.iloc[0] / equity.iloc[0] - 1.0

    return {
        "total_return": round(total, 4),
        "cagr": round(cagr, 4),
        "vol": round(vol, 4),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "max_drawdown": round(max_dd, 4),
        "calmar": round(calmar, 3),
        "win_rate_daily": round(float((ret > 0).mean()), 4),
        "days": int(len(ret)),
        "yearly": {str(k.year): round(float(v), 4) for k, v in yearly.items()},
    }
