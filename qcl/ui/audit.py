"""Audit page: ledger timeline, manifest, replay, roll ledger, data quality."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from ..audit.replay import replay_run
from .common import ROOT, SNAPSHOT, load_json

EVENT_CN = {
    "run_started": "运行开始",
    "state_transition": "状态流转",
    "tool_call": "工具调用",
    "llm_call": "模型调用",
    "candidate": "候选策略",
    "approval": "人工批准",
    "diagnosis": "诊断结论",
    "run_finished": "运行结束",
    "diagnostics": "诊断计算",
    "error": "错误",
}
ACTOR_CN = {
    "agent:researcher": "研究智能体",
    "agent:critic": "评审智能体",
    "agent:reporter": "报告智能体",
    "agent": "智能体",
    "human": "人工",
    "system": "系统",
}


def render(run_dir: Path) -> None:
    st.subheader("审计")
    st.caption("每次模型调用、工具调用、人工批准都在这里；重跑校验只读快照与策略规格，不调用模型。")

    ledger_rows = [json.loads(line) for line in (run_dir / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    frame = pd.DataFrame(
        [
            {
                "序号": row["seq"],
                "时间": row["ts"][11:19],
                "角色": ACTOR_CN.get(row["actor"], row["actor"]),
                "事件": EVENT_CN.get(row["event"], row["event"]),
                "工具": row.get("tool", ""),
                "状态": {"ok": "成功", "error": "失败"}.get(row.get("status", ""), row.get("status", "")),
            }
            for row in ledger_rows
        ]
    )
    st.dataframe(frame, use_container_width=True, hide_index=True, height=320)

    labels = [
        f"#{r['seq']} {EVENT_CN.get(r['event'], r['event'])} {r.get('tool', '')}".strip()
        for r in ledger_rows
    ]
    picked = st.selectbox("展开一条事件", labels)
    row = ledger_rows[labels.index(picked)]
    st.json(row)

    with st.expander("运行清单（哈希、版本、依赖）"):
        st.json(load_json(run_dir / "manifest.json"))

    col1, col2 = st.columns([1, 3])
    if col1.button("重跑校验", type="primary"):
        with st.spinner("重跑中..."):
            result = replay_run(run_dir, SNAPSHOT)
        if result["ok"]:
            st.success(f"重跑一致：{result['n_diffs']} 处差异（阈值 1e-9）")
        else:
            st.error(f"发现 {result['n_diffs']} 处差异")
            st.json(result["diffs"])

    st.markdown("### 换月记录（最近 20 条）")
    rolls = pd.read_csv(SNAPSHOT / "rolls.csv")
    st.dataframe(rolls.tail(20), use_container_width=True, hide_index=True)

    st.markdown("### 数据质量")
    quality = load_json(SNAPSHOT / "quality.json")
    st.dataframe(pd.DataFrame(quality)[["product", "rows", "first", "last", "rolls", "zero_volume_days"]], use_container_width=True, hide_index=True)
