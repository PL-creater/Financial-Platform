"""Live monitoring logic: positions, alerts, today's target.

Pure functions (no Streamlit) so they can be unit tested.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .backtest import config_from_spec
from .factors import composite_score


def latest_run(runs_root: Path) -> Path | None:
    if not runs_root.exists():
        return None
    runs = [
        d
        for d in runs_root.iterdir()
        if (d / "manifest.json").exists() and (d / "spec.json").exists() and (d / "weights.csv").exists()
    ]
    if not runs:
        return None
    return sorted(runs, key=lambda p: p.name, reverse=True)[0]


def last_rebalance(weights: pd.DataFrame) -> pd.Timestamp:
    changed = weights.diff().abs().sum(axis=1) > 1e-9
    dates = changed[changed].index
    return dates[-1] if len(dates) else weights.index[0]


def position_table(
    run_dir: Path,
    snapshot: dict[str, pd.DataFrame],
    quotes: dict[str, dict],
) -> tuple[pd.DataFrame, pd.Timestamp, float]:
    spec = json.loads((run_dir / "spec.json").read_text(encoding="utf-8"))
    weights = pd.read_csv(run_dir / "weights.csv", index_col=0, parse_dates=True)
    rebalance = last_rebalance(weights)
    current = weights.loc[rebalance]

    rows = []
    for code, weight in current.items():
        if abs(float(weight)) < 1e-4 or code not in snapshot:
            continue
        frame = snapshot[code]
        entry_rows = frame.loc[:rebalance]
        if entry_rows.empty:
            continue
        entry = float(entry_rows.iloc[-1]["open"])
        quote = quotes.get(code) or {}
        live = quote.get("last") or float(frame.iloc[-1]["close"])
        ret = live / entry - 1.0 if entry else 0.0
        rows.append(
            {
                "code": code,
                "side": "多" if weight > 0 else "空",
                "weight": round(float(weight), 3),
                "entry": round(entry, 2),
                "live": round(live, 2),
                "ret_since_entry": round(ret, 4),
                "contrib": round(float(weight) * ret, 4),
            }
        )
    table = pd.DataFrame(rows)
    total = float(table["contrib"].sum()) if not table.empty else 0.0
    return table, rebalance, total


def market_alerts(
    snapshot: dict[str, pd.DataFrame],
    quotes: dict[str, dict],
    move_threshold: float = 0.025,
    oi_threshold: float = 0.05,
) -> list[dict]:
    alerts: list[dict] = []
    for code, frame in snapshot.items():
        quote = quotes.get(code)
        if not quote:
            continue
        live = quote.get("last")
        change = quote.get("change_pct")
        if live is None:
            continue

        if change is not None and abs(change) >= move_threshold:
            direction = "涨" if change > 0 else "跌"
            alerts.append(
                {"code": code, "level": "high", "text": f"{code} 日内{direction} {change:+.2%}"}
            )

        closes = frame["close"].dropna()
        if len(closes) >= 60:
            ma60 = float(closes.rolling(60).mean().iloc[-1])
            prev = float(closes.iloc[-1])
            if prev < ma60 <= live:
                alerts.append({"code": code, "level": "medium", "text": f"{code} 上穿 60 日均线"})
            elif prev >= ma60 > live:
                alerts.append({"code": code, "level": "medium", "text": f"{code} 下穿 60 日均线"})

        last_oi = float(frame["oi"].iloc[-1])
        live_oi = quote.get("oi")
        if last_oi and live_oi:
            delta = live_oi / last_oi - 1.0
            if abs(delta) >= oi_threshold:
                alerts.append(
                    {"code": code, "level": "low", "text": f"{code} 持仓量较昨日 {delta:+.1%}"}
                )

    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(alerts, key=lambda a: order.get(a["level"], 3))


def today_targets(spec: dict, snapshot: dict[str, pd.DataFrame]) -> list[str]:
    close = pd.DataFrame({code: frame["close"] for code, frame in snapshot.items()}).sort_index()
    cfg = config_from_spec(spec)
    score = composite_score(close, cfg.factor_weights, cfg.lookbacks)
    latest = score.iloc[-1].dropna()
    if latest.empty:
        return []
    top_n = int(spec.get("portfolio", {}).get("top_n", 2))
    return list(latest.sort_values(ascending=False).index[:top_n])
