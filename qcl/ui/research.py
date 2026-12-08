"""Research page: question -> agent candidates -> edit -> approve."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ..agent.orchestrator import Orchestrator
from ..agent.spec import validate_spec
from .common import ROOT, pct


def mode_cn(mode: str) -> str:
    return {"offline": "离线（规则版）", "live": "实时模型", "offline_fallback": "离线（模型回退）"}.get(mode, mode)


def _summary(spec: dict) -> str:
    p = spec.get("portfolio", {})
    return (
        f"{'多空' if p.get('allow_short') else '只做多'} · 前 {p.get('top_n')} 名 · "
        f"{'周频' if p.get('rebalance') == 'W' else '月频'} · 目标波动 {pct(p.get('target_vol'))}"
    )


def render() -> None:
    st.subheader("研究台")
    st.caption("智能体只能产出结构化的策略规格并调用白名单工具；你不点“批准”，它不会跑回测。")

    state = st.session_state.get("agent_state")
    if state is None:
        question = st.text_area(
            "研究问题",
            "工业品期货的动量效应在月频上是否仍然有效？",
            height=80,
        )
        col1, col2 = st.columns([1, 3])
        offline = col1.toggle("离线模式（不调用大模型）", value=False)
        if col2.button("让智能体生成候选", type="primary"):
            with st.spinner("智能体正在提出假设..."):
                orch = Orchestrator(ROOT, question, offline=offline)
                st.session_state.agent_state = orch.start()
            st.rerun()
        return

    st.info(f"研究问题：{state['question']}　｜　智能体模式：{mode_cn(state['meta']['mode'])}")
    candidates = state["candidates"]
    labels = [f"{i + 1}. {c['name']}" for i, c in enumerate(candidates)]
    picked = st.radio("候选策略", labels, horizontal=False)
    index = labels.index(picked)
    spec = candidates[index]

    st.markdown(f"**假设**：{spec.get('hypothesis', '')}")
    st.caption(_summary(spec))

    edited = st.text_area(
        "策略规格（可直接改，改完必须重新校验）",
        json.dumps({k: v for k, v in spec.items() if k != "rationale"}, ensure_ascii=False, indent=2),
        height=300,
    )

    col1, col2, col3 = st.columns([1, 1, 3])
    if col2.button("批准并回测", type="primary"):
        try:
            new_spec = json.loads(edited)
        except json.JSONDecodeError as exc:
            st.error(f"JSON 解析失败：{exc}")
            return
        errors = validate_spec(new_spec)
        if errors:
            st.error("spec 校验失败：" + "；".join(errors))
            return
        with st.spinner("回测中..."):
            orch = Orchestrator(
                ROOT,
                state["question"],
                offline=state["meta"]["mode"] != "live",
            )
            result = orch.execute(state, new_spec)
        st.session_state.last_run = str(result["run_dir"])
        st.session_state.agent_state = None
        st.session_state["_switch_to"] = "结果"
        st.rerun()

    if col1.button("重新提问"):
        st.session_state.agent_state = None
        st.rerun()
