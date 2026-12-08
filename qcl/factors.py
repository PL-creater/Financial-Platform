"""Momentum factor library (P1: momentum family only)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def zscore_cs(frame: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional z-score per row."""
    mean = frame.mean(axis=1)
    std = frame.std(axis=1).replace(0.0, np.nan)
    return frame.sub(mean, axis=0).div(std, axis=0)


def factor_panel(close: pd.DataFrame, lookbacks: dict | None = None) -> dict[str, pd.DataFrame]:
    """All factors are computed from close prices only, using past data.

    ``close`` is indexed by date with one column per product.  Factor names are
    kept stable (mom60/mom20/ma60) even when the lookback is overridden, so a
    spec stays valid across diagnostics.
    """
    lb = {"long": 60, "short": 20, "ma": 60, **(lookbacks or {})}
    ret = close.pct_change()
    return {
        "mom60": close.pct_change(lb["long"]),
        "mom20": close.pct_change(lb["short"]),
        "ma60": close / close.rolling(lb["ma"]).mean() - 1.0,
        "vol20": ret.rolling(20).std() * np.sqrt(252.0),
    }


def composite_score(
    close: pd.DataFrame,
    weights: dict[str, float] | None = None,
    lookbacks: dict | None = None,
) -> pd.DataFrame:
    """Equal-ish blend of cross-sectional z-scores of the three momentum signals."""
    weights = weights or {"mom60": 0.5, "mom20": 0.25, "ma60": 0.25}
    factors = factor_panel(close, lookbacks)
    score = None
    for name, weight in weights.items():
        z = zscore_cs(factors[name])
        score = z * weight if score is None else score + z * weight
    return score
