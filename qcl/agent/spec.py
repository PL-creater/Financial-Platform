"""Research spec: the only structured object the Agent is allowed to produce."""

from __future__ import annotations

from copy import deepcopy

from ..products import PRODUCTS

SPEC_VERSION = 1
FACTOR_IDS = ("mom60", "mom20", "ma60")

DEFAULT_SPEC: dict = {
    "spec_version": SPEC_VERSION,
    "name": "工业品动量（只做多，月频）",
    "hypothesis": "工业品期货的动量效应在月频上仍然有效，且只做多可以避开空头腿的拖累。",
    "universe": ["RB", "I", "CU", "AL", "TA", "MA"],
    "factors": {"mom60": 0.5, "mom20": 0.25, "ma60": 0.25},
    "portfolio": {
        "allow_short": False,
        "top_n": 2,
        "rebalance": "M",
        "target_vol": 0.10,
        "max_gross": 2.0,
        "max_weight": 0.60,
    },
    "sample": {"start": "2019-07-01", "end": "2026-12-31", "is_end": "2023-12-31"},
}


def default_spec(**overrides) -> dict:
    spec = deepcopy(DEFAULT_SPEC)
    spec.update(overrides)
    return spec


def validate_spec(spec: dict) -> list[str]:
    """Return a list of human-readable errors; empty means valid."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["spec must be an object"]
    if spec.get("spec_version") != SPEC_VERSION:
        errors.append(f"spec_version must be {SPEC_VERSION}")

    if not str(spec.get("name", "")).strip():
        errors.append("name is required")

    universe = spec.get("universe")
    if not isinstance(universe, list) or not universe:
        errors.append("universe must be a non-empty list")
    else:
        unknown = [c for c in universe if c not in PRODUCTS]
        if unknown:
            errors.append(f"unknown products: {unknown}")
        if len(set(universe)) != len(universe):
            errors.append("universe has duplicates")

    factors = spec.get("factors")
    if not isinstance(factors, dict) or not factors:
        errors.append("factors must be a non-empty object")
    else:
        for key, weight in factors.items():
            if key not in FACTOR_IDS:
                errors.append(f"unknown factor: {key}")
            if not isinstance(weight, (int, float)) or not -3 <= weight <= 3:
                errors.append(f"factor weight out of range: {key}")
        if sum(abs(float(w)) for w in factors.values()) <= 0:
            errors.append("factor weights sum to zero")

    portfolio = spec.get("portfolio") or {}
    if portfolio.get("rebalance") not in {"W", "M"}:
        errors.append("portfolio.rebalance must be W or M")
    if not 1 <= int(portfolio.get("top_n", 0)) <= 5:
        errors.append("portfolio.top_n must be 1..5")
    if not 0.02 <= float(portfolio.get("target_vol", 0)) <= 0.40:
        errors.append("portfolio.target_vol must be 0.02..0.40")
    if not 1.0 <= float(portfolio.get("max_gross", 0)) <= 4.0:
        errors.append("portfolio.max_gross must be 1..4")
    if not 0.1 <= float(portfolio.get("max_weight", 0)) <= 1.0:
        errors.append("portfolio.max_weight must be 0.1..1.0")

    sample = spec.get("sample") or {}
    for key in ("start", "end", "is_end"):
        if not sample.get(key):
            errors.append(f"sample.{key} is required")

    return errors
