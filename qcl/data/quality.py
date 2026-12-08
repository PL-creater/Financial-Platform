"""Data quality checks shared by the snapshot builder and the audit page."""

from __future__ import annotations

import pandas as pd


def check_frame(frame: pd.DataFrame, product: str) -> list[dict]:
    """Return a list of {product, check, value, ok} records."""
    issues: list[dict] = []

    dup = int(frame.index.duplicated().sum())
    issues.append({"product": product, "check": "duplicate_dates", "value": dup, "ok": dup == 0})

    nan = int(frame[["open", "high", "low", "close"]].isna().any(axis=1).sum())
    issues.append({"product": product, "check": "nan_ohlc_rows", "value": nan, "ok": nan == 0})

    zero_vol = int((frame["volume"].fillna(0) <= 0).sum())
    issues.append({"product": product, "check": "zero_volume_days", "value": zero_vol, "ok": zero_vol == 0})

    ret = frame["close"].pct_change()
    jumps = int((ret.abs() > 0.15).sum())
    issues.append({"product": product, "check": "abs_move_gt_15pct", "value": jumps, "ok": jumps == 0})

    bad_hl = int((frame["high"] < frame["low"]).sum())
    issues.append({"product": product, "check": "high_below_low", "value": bad_hl, "ok": bad_hl == 0})

    return issues
