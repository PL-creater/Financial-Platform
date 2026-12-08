"""Live quotes for the six products (main continuous contracts).

This layer is for *display and today's signal preview only*.  Backtests and
audit replays never read it: they use the frozen snapshot so that results stay
reproducible.
"""

from __future__ import annotations

import re
import urllib.request
from datetime import datetime

import pandas as pd

from ..products import CODES

LIVE_URL = "https://hq.sinajs.cn/list={symbols}"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn/",
}

# Field positions in the nf_ (domestic futures) payload.
F_NAME, F_TIME, F_OPEN, F_HIGH, F_LOW = 0, 1, 2, 3, 4
F_BID, F_ASK, F_LAST, F_PREV_SETTLE = 6, 7, 8, 10
F_OI, F_VOLUME, F_DATE = 13, 14, 17


def fetch_live(codes: list[str] | None = None, timeout: int = 12) -> pd.DataFrame:
    codes = codes or CODES
    symbols = ",".join(f"nf_{code}0" for code in codes)
    req = urllib.request.Request(LIVE_URL.format(symbols=symbols), headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=timeout).read().decode("gbk", "ignore")

    rows: list[dict] = []
    for match in re.finditer(r'hq_str_nf_(\w+)="([^"]*)"', raw):
        raw_code, payload = match.group(1), match.group(2)
        code = raw_code[:-1] if raw_code.endswith("0") else raw_code
        if not payload:
            continue
        parts = payload.split(",")

        def num(index: int) -> float | None:
            try:
                value = float(parts[index])
                return value
            except (IndexError, ValueError):
                return None

        last = num(F_LAST) or num(F_BID) or num(F_ASK)
        prev_settle = num(F_PREV_SETTLE)
        change_pct = None
        if last and prev_settle:
            change_pct = last / prev_settle - 1.0
        rows.append(
            {
                "code": code,
                "name": parts[F_NAME],
                "last": last,
                "prev_settle": prev_settle,
                "change_pct": change_pct,
                "open": num(F_OPEN),
                "high": num(F_HIGH),
                "low": num(F_LOW),
                "volume": num(F_VOLUME),
                "oi": num(F_OI),
                "quote_time": parts[F_TIME] if len(parts) > F_TIME else "",
                "trade_date": parts[F_DATE] if len(parts) > F_DATE else "",
                "fetched_at": datetime.now().isoformat(timespec="seconds"),
            }
        )
    return pd.DataFrame(rows)


def is_market_open(now: datetime | None = None) -> bool:
    """Rough session check (China time), used only to label the live banner."""
    now = now or datetime.now()
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    day = (9 * 60 <= minutes <= 10 * 60 + 15) or (10 * 60 + 30 <= minutes <= 11 * 60 + 30)
    day = day or (13 * 60 + 30 <= minutes <= 15 * 60)
    night = 21 * 60 <= minutes <= 23 * 60 + 59
    return day or night
