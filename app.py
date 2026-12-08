"""Streamlit entry point: password gate + three views + live ticker."""

from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "vendor"))
sys.path.insert(0, str(BASE))

import streamlit as st  # noqa: E402

from qcl.ui import audit, common, monitor, research, results  # noqa: E402

st.set_page_config(page_title="工业品量化研究台", page_icon="📈", layout="wide")


def login() -> bool:
    if st.session_state.get("auth"):
        return True
    st.title("工业品期货量化研究台")
    st.caption("金融工程课程作业原型 · 演示口令访问 · 不接实盘")
    with st.form("login"):
        password = st.text_input("访问口令", type="password")
        submitted = st.form_submit_button("进入")
    if submitted:
        if password == common.app_password():
            st.session_state.auth = True
            st.rerun()
        else:
            st.error("口令错误")
    return False


if not login():
    st.stop()

common.ensure_demo_run()

st.sidebar.title("工业品量化研究台")
if "_switch_to" in st.session_state:
    st.session_state["view"] = st.session_state.pop("_switch_to")

runs = common.list_runs()
names = [r.name for r in runs]
last_run = st.session_state.get("last_run")
default_index = 0
if last_run and Path(last_run).name in names:
    default_index = names.index(Path(last_run).name)

view = st.sidebar.radio("页面", ["研究台", "盯盘", "结果", "审计"], key="view")
selected = st.sidebar.selectbox("运行记录", names, index=default_index) if names else None
st.sidebar.caption("数据：2019-07 至 2026-12-07 冻结快照 · 实时行情仅展示")

common.render_live()

run_dir = common.ROOT / "runs" / selected if selected else None
if view == "研究台":
    research.render()
elif view == "盯盘":
    monitor.render()
elif view == "结果":
    if run_dir:
        results.render(run_dir)
    else:
        st.info("还没有运行记录，先去研究台让 Agent 生成候选。")
else:
    if run_dir:
        audit.render(run_dir)
    else:
        st.info("还没有运行记录，先去研究台跑一次。")
