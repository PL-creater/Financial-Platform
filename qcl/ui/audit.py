"""Audit page: ledger timeline, manifest, replay, roll ledger, data quality."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from ..audit.replay import replay_run
from .common import ROOT, SNAPSHOT, load_json


def render(run_dir: Path) -> None:
    st.subheader("审计")
    st.caption("每次模型调用、工具调用、人工批准都在这里；replay 只读快照与 spec，不调用 LLM。")

    ledger_rows = [json.loads(line) for line in (run_dir / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    frame = pd.DataFrame(
        [
            {
                "seq": row["seq"],
                "time": row["ts"][11:19],
                "actor": row["actor"],
                "event": row["event"],
                "tool": row.get("tool", ""),
                "status": row.get("status", ""),
            }
            for row in ledger_rows
        ]
    )
    st.dataframe(frame, use_container_width=True, hide_index=True, height=320)

    labels = [f"#{r['seq']} {r['event']} {r.get('tool', '')}" for r in ledger_rows]
    picked = st.selectbox("展开一条事件", labels)
    row = ledger_rows[labels.index(picked)]
    st.json(row)

    with st.expander("manifest（哈希、版本、依赖）"):
        st.json(load_json(run_dir / "manifest.json"))

    col1, col2 = st.columns([1, 3])
    if col1.button("Replay 重跑", type="primary"):
        with st.spinner("重跑中..."):
            result = replay_run(run_dir, SNAPSHOT)
        if result["ok"]:
            st.success(f"Replay 一致：{result['n_diffs']} 处差异（阈值 1e-9）")
        else:
            st.error(f"发现 {result['n_diffs']} 处差异")
            st.json(result["diffs"])

    st.markdown("### 换月记录（最近 20 条）")
    rolls = pd.read_csv(SNAPSHOT / "rolls.csv")
    st.dataframe(rolls.tail(20), use_container_width=True, hide_index=True)

    st.markdown("### 数据质量")
    quality = load_json(SNAPSHOT / "quality.json")
    st.dataframe(pd.DataFrame(quality)[["product", "rows", "first", "last", "rolls", "zero_volume_days"]], use_container_width=True, hide_index=True)
