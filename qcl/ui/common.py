"""Shared UI helpers."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "data" / "snapshot"


def ensure_demo_run() -> None:
    """Seed a pre-computed run so first-time visitors see results immediately."""
    runs_dir = ROOT / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    if any(runs_dir.iterdir()):
        return
    demo = ROOT / "data" / "demo_run"
    if demo.exists():
        shutil.copytree(demo, runs_dir / "20261208-demo")


def app_password() -> str:
    """Kept for backwards compatibility; the app no longer asks for a password."""
    return ""


def list_runs() -> list[Path]:
    runs_dir = ROOT / "runs"
    if not runs_dir.exists():
        return []
    runs = [
        d
        for d in runs_dir.iterdir()
        if (d / "manifest.json").exists()
        and (d / "spec.json").exists()
        and (d / "ledger.jsonl").exists()
    ]
    return sorted(runs, key=lambda p: p.name, reverse=True)


def load_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pct(value, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%" if isinstance(value, (int, float)) else "-"


def num(value, digits: int = 2) -> str:
    return f"{value:.{digits}f}" if isinstance(value, (int, float)) else "-"


@st.cache_data(ttl=20, show_spinner=False)
def _live_rows() -> list[dict]:
    from qcl.data.live import fetch_live

    return fetch_live().to_dict(orient="records")


def render_live() -> None:
    try:
        rows = _live_rows()
    except Exception as exc:  # noqa: BLE001
        st.warning(f"实时行情不可用，当前为快照模式（{type(exc).__name__}）")
        return
    if not rows:
        st.warning("实时行情返回为空，当前为快照模式")
        return
    st.markdown("##### 实时行情")
    cols = st.columns(len(rows))
    for col, row in zip(cols, rows):
        change = row.get("change_pct")
        col.metric(
            row["code"],
            num(row.get("last"), 0),
            f"{change * 100:+.2f}%" if isinstance(change, (int, float)) else None,
        )
    stamp = rows[0].get("quote_time", "")
    st.caption(f"实时行情 · 行情时间 {stamp[:2]}:{stamp[2:4]}:{stamp[4:6]} · 每 20 秒刷新 · 仅供展示，不参与回测")
