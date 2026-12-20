"""Streamlit entry point: hero, live ticker, three-line navigation."""

from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "vendor"))
sys.path.insert(0, str(BASE))

import streamlit as st  # noqa: E402

from qcl.data.live import is_market_open  # noqa: E402
from qcl.ui import audit, common, monitor, research, results, theme  # noqa: E402

st.set_page_config(
    page_title="工业品期货 · 量化研究台",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

theme.inject()

PAGES = ["研究台", "盯盘", "结果", "审计"]

common.ensure_demo_run()
theme.brand(is_market_open())
theme.hero()
common.render_live()

if "_switch_to" in st.session_state:
    st.session_state["view"] = st.session_state.pop("_switch_to")

if hasattr(st, "segmented_control"):
    view = st.segmented_control(
        "页面", PAGES, default="研究台", label_visibility="collapsed", key="view"
    ) or "研究台"
else:  # pragma: no cover - older Streamlit
    view = st.radio("页面", PAGES, horizontal=True, label_visibility="collapsed")

runs = common.list_runs()
run_dir = None
if view in ("结果", "审计"):
    if runs:
        names = [r.name for r in runs]
        last = st.session_state.get("last_run")
        default_index = names.index(Path(last).name) if last and Path(last).name in names else 0
        selected = st.selectbox("运行记录", names, index=default_index)
        run_dir = common.ROOT / "runs" / selected
    else:
        st.info("还没有运行记录，先去研究台让 Agent 生成候选。")

if view == "研究台":
    research.render()
elif view == "盯盘":
    monitor.render()
elif view == "结果":
    if run_dir:
        results.render(run_dir)
elif view == "审计":
    if run_dir:
        audit.render(run_dir)

st.caption(
    "数据：2019-07 至 2026-12-07 冻结快照 · 实时行情仅用于展示 · "
    "不构成投资建议，不接实盘"
)
