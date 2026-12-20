"""Research page: question -> agent candidates -> form-based spec edit -> approve."""

from __future__ import annotations

import json
from datetime import date

import streamlit as st

from ..agent.orchestrator import Orchestrator
from ..agent.spec import validate_spec
from ..products import PRODUCTS
from .common import ROOT, pct

FACTOR_LABELS = {
    "mom60": "长期动量权重（60 日）",
    "mom20": "短期动量权重（20 日）",
    "ma60": "均线趋势权重（价格/60 日均线）",
}
UNIVERSE_LABELS = {code: f"{code} · {PRODUCTS[code].name}" for code in PRODUCTS}


def mode_cn(mode: str) -> str:
    return {
        "offline": "离线（规则版）",
        "live": "实时模型",
        "offline_fallback": "离线（模型回退）",
    }.get(mode, mode)


def _summary(spec: dict) -> str:
    p = spec.get("portfolio", {})
    return (
        f"{'多空' if p.get('allow_short') else '只做多'} · 前 {p.get('top_n')} 名 · "
        f"{'周频' if p.get('rebalance') == 'W' else '月频'} · 目标波动 {pct(p.get('target_vol'))}"
    )


def _spec_form(spec: dict, key_prefix: str) -> dict:
    """Render friendly controls and return the assembled spec."""
    name = st.text_input("策略名称", spec.get("name", "工业品动量"), key=f"{key_prefix}_name")
    hypothesis = st.text_area(
        "假设", spec.get("hypothesis", ""), height=70, key=f"{key_prefix}_hypothesis"
    )

    universe = st.multiselect(
        "品种（可多选，至少 2 个）",
        options=list(PRODUCTS),
        default=[c for c in spec.get("universe", list(PRODUCTS)) if c in PRODUCTS],
        format_func=lambda code: UNIVERSE_LABELS.get(code, code),
        key=f"{key_prefix}_universe",
    )

    st.markdown("**因子权重**（正数=顺势，负数=反转；三个都设 0 不合法）")
    factors_default = spec.get("factors", {})
    cols = st.columns(3)
    factors = {}
    for idx, (fid, label) in enumerate(FACTOR_LABELS.items()):
        factors[fid] = cols[idx].slider(
            label,
            min_value=-1.0,
            max_value=1.0,
            step=0.05,
            value=float(factors_default.get(fid, 0.0)),
            key=f"{key_prefix}_f_{fid}",
        )

    p = spec.get("portfolio", {})
    c1, c2, c3, c4 = st.columns(4)
    allow_short = (
        c1.selectbox(
            "方向",
            options=[False, True],
            index=1 if p.get("allow_short") else 0,
            format_func=lambda v: "多空对称" if v else "只做多",
            key=f"{key_prefix}_short",
        )
        is True
    )
    top_n = c2.slider("持仓数", 1, 3, int(p.get("top_n", 2)), key=f"{key_prefix}_topn")
    rebalance = c3.selectbox(
        "调仓频率",
        options=["M", "W"],
        index=0 if p.get("rebalance", "M") == "M" else 1,
        format_func=lambda v: "月频" if v == "M" else "周频",
        key=f"{key_prefix}_rebal",
    )
    target_vol_pct = c4.slider(
        "目标波动",
        5,
        20,
        int(round(float(p.get("target_vol", 0.10)) * 100)),
        step=1,
        format="%d%%",
        key=f"{key_prefix}_vol",
    )

    sample = spec.get("sample", {})
    look = spec.get("lookbacks", {})

    with st.expander("高级设置（仓位上限、回看期、样本区间）"):
        a1, a2 = st.columns(2)
        max_gross = a1.slider(
            "最大总仓位（倍）", 1.0, 2.0, float(p.get("max_gross", 2.0)), 0.25,
            key=f"{key_prefix}_gross",
        )
        max_weight = a2.slider(
            "单品种权重上限", 0.2, 0.8, float(p.get("max_weight", 0.6)), 0.05,
            key=f"{key_prefix}_maxw",
        )
        b1, b2, b3 = st.columns(3)
        look_long = b1.slider("长期动量回看（日）", 20, 120, int(look.get("long", 60)), 10, key=f"{key_prefix}_l_long")
        look_short = b2.slider("短期动量回看（日）", 5, 40, int(look.get("short", 20)), 5, key=f"{key_prefix}_l_short")
        look_ma = b3.slider("均线回看（日）", 20, 120, int(look.get("ma", 60)), 10, key=f"{key_prefix}_l_ma")
        d1, d2, d3 = st.columns(3)

        def _d(value: str, fallback: str) -> date:
            try:
                return date.fromisoformat(value)
            except Exception:  # noqa: BLE001
                return date.fromisoformat(fallback)

        start = d1.date_input("起始日", _d(sample.get("start", ""), "2019-07-01"), key=f"{key_prefix}_start")
        end = d2.date_input("结束日", _d(sample.get("end", ""), "2026-12-31"), key=f"{key_prefix}_end")
        is_end = d3.date_input("样本内截止日", _d(sample.get("is_end", ""), "2023-12-31"), key=f"{key_prefix}_is_end")

    return {
        "spec_version": 1,
        "name": name.strip() or "未命名策略",
        "hypothesis": hypothesis.strip(),
        "universe": list(universe),
        "factors": {k: round(float(v), 3) for k, v in factors.items()},
        "portfolio": {
            "allow_short": bool(allow_short),
            "top_n": int(top_n),
            "rebalance": rebalance,
            "target_vol": round(target_vol_pct / 100.0, 3),
            "max_gross": float(max_gross),
            "max_weight": float(max_weight),
        },
        "lookbacks": {"long": int(look_long), "short": int(look_short), "ma": int(look_ma)},
        "sample": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "is_end": is_end.isoformat(),
        },
    }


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

    prefix = f"{state['run_id']}_{index}"
    edited = _spec_form(spec, prefix)

    errors = validate_spec(edited)
    if errors:
        st.error("当前设置不合法：" + "；".join(errors))

    with st.expander("查看当前规格（只读）"):
        st.code(json.dumps(edited, ensure_ascii=False, indent=2), language="json")

    col1, col2, col3 = st.columns([1, 1, 3])
    if col2.button("批准并回测", type="primary", disabled=bool(errors)):
        with st.spinner("回测中..."):
            orch = Orchestrator(
                ROOT,
                state["question"],
                offline=state["meta"]["mode"] != "live",
            )
            result = orch.execute(state, edited)
        st.session_state.last_run = str(result["run_dir"])
        st.session_state.agent_state = None
        st.session_state["_switch_to"] = "结果"
        st.rerun()

    if col1.button("重新提问"):
        st.session_state.agent_state = None
        st.rerun()
