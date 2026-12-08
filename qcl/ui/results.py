"""Results page: metrics, equity curve, drawdown, yearly returns, diagnosis."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from ..audit.ledger import Ledger
from ..backtest import config_from_spec, load_snapshot
from ..diagnostics import null_test, parameter_grid
from .common import SNAPSHOT, load_json, num, pct


def _load_curve(path: Path) -> pd.Series:
    frame = pd.read_csv(path, index_col=0, parse_dates=True)
    return frame.iloc[:, 0].astype(float)


def render(run_dir: Path) -> None:
    import plotly.graph_objects as go  # lazy: keeps login page startup memory low

    metrics = load_json(run_dir / "metrics.json")
    spec = load_json(run_dir / "spec.json")
    diagnosis = load_json(run_dir / "diagnosis.json")
    equity = _load_curve(run_dir / "equity.csv")
    bench = _load_curve(run_dir / "benchmark.csv")

    st.subheader(spec.get("name", run_dir.name))
    st.caption(f"run_id {run_dir.name}　｜　{spec['sample']['start']} 至 {spec['sample']['end']}")

    cols = st.columns(6)
    cols[0].metric("年化收益", pct(metrics.get("cagr")))
    cols[1].metric("年化波动", pct(metrics.get("vol")))
    cols[2].metric("Sharpe", num(metrics.get("sharpe")))
    cols[3].metric("最大回撤", pct(metrics.get("max_drawdown")))
    cols[4].metric("样本外 Sharpe", num(metrics.get("out_of_sample", {}).get("sharpe")))
    cols[5].metric("年化换手", f"{metrics.get('turnover_annual', 0):.1f}x")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=equity.index, y=equity / equity.iloc[0], name="策略", line=dict(color="#c0392b", width=2)))
    fig.add_trace(go.Scatter(x=bench.index, y=bench / bench.iloc[0], name="等权基准", line=dict(color="#7f8c8d", width=1.5, dash="dot")))
    split = pd.Timestamp(spec["sample"]["is_end"])
    fig.add_vrect(x0=equity.index[0], x1=split, fillcolor="grey", opacity=0.08, line_width=0)
    fig.add_annotation(x=split, y=1.02, yref="paper", text="样本外 →", showarrow=False, font=dict(size=11))
    fig.update_layout(
        template="streamlit",
        title=dict(text="净值曲线：策略 vs 等权基准", font=dict(size=15)),
        height=410,
        margin=dict(l=10, r=10, t=52, b=10),
        legend=dict(orientation="h"),
    )
    st.plotly_chart(fig, use_container_width=True)

    dd = equity / equity.cummax() - 1.0
    fig_dd = go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", line=dict(color="#e67e22", width=1)))
    fig_dd.update_layout(
        template="streamlit",
        title=dict(text="回撤", font=dict(size=15)),
        height=250,
        margin=dict(l=10, r=10, t=48, b=10),
        yaxis_tickformat=".0%",
    )
    st.plotly_chart(fig_dd, use_container_width=True)

    yearly = metrics.get("yearly", {})
    fig_y = go.Figure(
        go.Bar(
            x=list(yearly.keys()),
            y=[v * 100 for v in yearly.values()],
            marker_color=["#27ae60" if v >= 0 else "#c0392b" for v in yearly.values()],
        )
    )
    fig_y.update_layout(
        template="streamlit",
        title=dict(text="分年收益", font=dict(size=15)),
        height=270,
        margin=dict(l=10, r=10, t=48, b=10),
        yaxis_title="%",
    )
    st.plotly_chart(fig_y, use_container_width=True)

    verdict = diagnosis.get("verdict", "-")
    st.markdown(f"### 诊断：{verdict}")
    for issue in diagnosis.get("issues", []):
        st.markdown(f"- {issue}")
    for suggestion in diagnosis.get("suggestions", []):
        st.caption(f"建议：{suggestion}")

    st.markdown("### 可信度诊断")
    diag_path = run_dir / "diagnostics.json"
    if not diag_path.exists():
        st.caption("尚未运行。Null test 会把信号在截面上随机打乱 30 次，看真实 Sharpe 是否只是运气。")
        if st.button("运行诊断（约 40 秒）"):
            with st.spinner("跑 null test 与参数网格..."):
                panel = load_snapshot(SNAPSHOT)
                cfg = config_from_spec(spec)
                payload = {
                    "null_test": null_test(panel, cfg, n=30),
                    "parameter_grid": parameter_grid(panel, cfg),
                }
                diag_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                Ledger(run_dir / "ledger.jsonl", run_dir.name).append(
                    "diagnostics",
                    "system",
                    p_value=payload["null_test"]["p_value"],
                    grid_best=payload["parameter_grid"]["best"],
                )
            st.rerun()
    else:
        diag = load_json(diag_path)
        nt = diag["null_test"]
        grid = diag["parameter_grid"]
        cols = st.columns(3)
        cols[0].metric("真实 Sharpe", num(nt["actual_sharpe"]))
        cols[1].metric("打乱后均值", num(nt["null_mean"]))
        cols[2].metric("p 值", num(nt["p_value"]))
        st.caption(
            "p 值 = 打乱后的 Sharpe 超过真实值的比例；p 越大，越说明这点收益可能只是运气。"
        )
        fig_null = go.Figure(go.Histogram(x=nt["sharpes"], nbinsx=12, marker_color="#95a5a6"))
        fig_null.add_vline(x=nt["actual_sharpe"], line_color="#c0392b", line_width=2)
        fig_null.update_layout(
            template="streamlit",
            title=dict(text="Null test：打乱信号后的 Sharpe 分布", font=dict(size=15)),
            height=270,
            margin=dict(l=10, r=10, t=48, b=10),
            xaxis_title="打乱信号后的 Sharpe",
        )
        st.plotly_chart(fig_null, use_container_width=True)

        longs, tops = grid["longs"], grid["top_ns"]
        z = [
            [next(c["sharpe"] for c in grid["cells"] if c["long"] == long and c["top_n"] == top) for top in tops]
            for long in longs
        ]
        fig_grid = go.Figure(
            go.Heatmap(
                z=z,
                x=[f"前 {t} 名" for t in tops],
                y=[f"{long} 日" for long in longs],
                colorscale="RdYlGn",
                text=[[f"{v:.2f}" for v in row] for row in z],
                texttemplate="%{text}",
            )
        )
        fig_grid.update_layout(
            template="streamlit",
            title=dict(text="参数敏感性：回看期 × 持仓数（Sharpe）", font=dict(size=15)),
            height=280,
            margin=dict(l=10, r=10, t=48, b=10),
            xaxis_title="持仓数",
            yaxis_title="动量回看期",
        )
        st.plotly_chart(fig_grid, use_container_width=True)
        st.caption(
            f"网格最优 {grid['best']['long']} 日/前 {grid['best']['top_n']} 名 "
            f"Sharpe {grid['best']['sharpe']}；最差 {grid['worst']['sharpe']}。"
        )

    st.download_button(
        "下载 Markdown 报告",
        data=(run_dir / "report.md").read_text(encoding="utf-8"),
        file_name=f"{run_dir.name}_report.md",
        mime="text/markdown",
    )
