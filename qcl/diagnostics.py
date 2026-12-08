"""Credibility diagnostics: null test and parameter sensitivity.

Both reuse the same deterministic engine; they only change the signal or a
parameter, so every diagnostic run is itself reproducible.
"""

from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np
import pandas as pd

from .backtest import BacktestConfig, run_backtest


def null_test(panel: dict, cfg: BacktestConfig, n: int = 50, seed: int = 0) -> dict:
    """Shuffle the signal cross-sectionally and compare Sharpe distributions."""
    base = run_backtest(panel, cfg)
    actual = float(base["metrics"]["sharpe"])
    score = base["score"]
    rng = np.random.default_rng(seed)

    sharpes: list[float] = []
    for _ in range(n):
        values = score.to_numpy(copy=True)
        for row in values:
            rng.shuffle(row)
        shuffled = pd.DataFrame(values, index=score.index, columns=score.columns)
        result = run_backtest(panel, cfg, score_override=shuffled)
        sharpes.append(float(result["metrics"]["sharpe"]))

    arr = np.array(sharpes)
    p_value = float((np.sum(arr >= actual) + 1) / (n + 1))
    return {
        "actual_sharpe": round(actual, 4),
        "null_mean": round(float(arr.mean()), 4),
        "null_std": round(float(arr.std()), 4),
        "null_p95": round(float(np.percentile(arr, 95)), 4),
        "p_value": round(p_value, 4),
        "n": n,
        "sharpes": [round(float(x), 4) for x in sharpes],
    }


def parameter_grid(
    panel: dict,
    cfg: BacktestConfig,
    longs: tuple[int, ...] = (40, 60, 90),
    top_ns: tuple[int, ...] = (1, 2, 3),
) -> dict:
    """Sharpe heatmap over momentum lookback x number of holdings."""
    cells: list[dict] = []
    for long in longs:
        for top_n in top_ns:
            lookbacks = {**cfg.lookbacks, "long": long}
            trial = replace(copy.deepcopy(cfg), lookbacks=lookbacks, top_n=top_n)
            result = run_backtest(panel, trial)
            cells.append(
                {
                    "long": long,
                    "top_n": top_n,
                    "sharpe": round(float(result["metrics"]["sharpe"]), 4),
                    "cagr": round(float(result["metrics"]["cagr"]), 4),
                }
            )
    return {
        "longs": list(longs),
        "top_ns": list(top_ns),
        "cells": cells,
        "best": max(cells, key=lambda c: c["sharpe"]),
        "worst": min(cells, key=lambda c: c["sharpe"]),
    }
