"""Static contract specifications for the six industrial products.

All values are deliberately simple and documented as assumptions:
- multiplier: contract size (units per lot)
- tick: minimum price fluctuation
- fee_bps: one-way commission as basis points of notional (conservative flat assumption)
- sector: used for exposure / attribution
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    code: str
    name: str
    exchange: str
    sector: str
    multiplier: float
    tick: float
    fee_bps: float


PRODUCTS: dict[str, Product] = {
    "RB": Product("RB", "螺纹钢", "SHFE", "黑色", 10.0, 1.0, 0.5),
    "I": Product("I", "铁矿石", "DCE", "黑色", 100.0, 0.5, 0.5),
    "CU": Product("CU", "铜", "SHFE", "有色", 5.0, 10.0, 0.5),
    "AL": Product("AL", "铝", "SHFE", "有色", 5.0, 5.0, 0.5),
    "TA": Product("TA", "PTA", "CZCE", "能化", 5.0, 2.0, 0.5),
    "MA": Product("MA", "甲醇", "CZCE", "能化", 10.0, 1.0, 0.5),
}

CODES: list[str] = list(PRODUCTS)
