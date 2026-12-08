"""Sina futures daily K-line client with an on-disk raw cache.

Endpoint returns one year of daily data per contract, including expired
contracts (roughly back to contracts expiring in 2019).  We cache every raw
response so that the snapshot can be rebuilt without hitting the network.
"""

from __future__ import annotations

import gzip
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

BASE_URL = (
    "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/"
    "var%20_{sym}=/InnerFuturesNewService.getDailyKLine?symbol={sym}"
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn/",
}
NUMERIC = ["open", "high", "low", "close", "volume", "oi", "settle"]
RENAME = {
    "d": "date",
    "o": "open",
    "h": "high",
    "l": "low",
    "c": "close",
    "v": "volume",
    "p": "oi",
    "s": "settle",
}


def _http_get(symbol: str, timeout: int = 25, retries: int = 3) -> list[dict]:
    url = BASE_URL.format(sym=symbol)
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            raw = urllib.request.urlopen(req, timeout=timeout).read().decode("gbk", "ignore")
            match = re.search(r"\((\[.*\])\)", raw, re.S)
            if not match:
                return []
            return json.loads(match.group(1))
        except Exception as exc:  # noqa: BLE001 - network boundary
            last_error = exc
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"fetch {symbol} failed: {last_error}")


def contract_codes(product: str, start_year: int = 2017, end_year: int = 2027) -> list[str]:
    codes: list[str] = []
    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            codes.append(f"{product}{year % 100:02d}{month:02d}")
    return codes


def fetch_contract(product: str, code: str, cache_dir: Path) -> pd.DataFrame | None:
    path = cache_dir / product / f"{code}.json.gz"
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            rows = json.load(fh)
    else:
        rows = _http_get(code)
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(rows, fh)
    if not rows:
        return None

    df = pd.DataFrame(rows).rename(columns=RENAME)
    missing = [c for c in ["date", *NUMERIC] if c not in df.columns]
    if missing:
        return None
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "close"]).sort_values("date")
    df["contract"] = code
    return df


def fetch_product(
    product: str,
    cache_dir: Path,
    workers: int = 8,
    start_year: int = 2017,
    end_year: int = 2027,
) -> dict[str, pd.DataFrame]:
    codes = contract_codes(product, start_year, end_year)
    out: dict[str, pd.DataFrame] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_contract, product, code, cache_dir): code for code in codes}
        for fut in as_completed(futures):
            code = futures[fut]
            try:
                df = fut.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  [warn] {code}: {exc}")
                continue
            if df is not None and len(df) >= 20:
                out[code] = df
    return out
