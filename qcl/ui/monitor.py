"""Live monitoring page: quotes, positions, alerts, next-session targets."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from ..backtest import load_snapshot
from ..data.live import fetch_live, is_market_open
from ..monitor import latest_run, market_alerts, position_table, today_targets
from .common import ROOT, SNAPSHOT, load_json


@st.cache_data(ttl=600, show_spinner=False)
def _snapshot():
    return load_snapshot(SNAPSHOT)


def _quotes() -> tuple[dict[str, dict], str]:
    frame = fetch_live()
    quotes = {row["code"]: row for row in frame.to_dict(orient="records")}
    stamp = datetime.now().strftime("%H:%M:%S")
    return quotes, stamp


def _render_panel() -> None:
    st.caption(
        f"行情时间 {datetime.now().strftime('%H:%M:%S')} · "
        f"{'交易中' if is_market_open() else '已收盘（显示最后报价）'} · 数据仅用于展示，不进入回测"
    )
    try:
        quotes, stamp = _quotes()
    except Exception as exc:  # noqa: BLE001
        st.warning(f"实时行情不可用：{type(exc).__name__}")
        return

    rows = []
    for code, q in quotes.items():
        change = q.get("change_pct")
        rows.append(
            {
                "代码": code,
                "最新": q.get("last"),
                "涨跌": f"{change:+.2%}" if isinstance(change, (int, float)) else "-",
                "最高": q.get("high"),
                "最低": q.get("low"),
                "成交量": q.get("volume"),
                "持仓量": q.get("oi"),
                "行情时间": q.get("quote_time"),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True, height=260)

    snapshot = _snapshot()
    alerts = market_alerts(snapshot, quotes)
    if alerts:
        st.markdown("**异动提醒**")
        for alert in alerts[:8]:
            icon = {"high": "🔴", "medium": "🟠", "low": "⚪"}.get(alert["level"], "⚪")
            st.markdown(f"{icon} {alert['text']}")
    else:
        st.caption("暂无超过阈值的异动。")

    run_dir = latest_run(ROOT / "runs")
    if run_dir is None:
        st.info("还没有运行记录，去研究台跑一次后这里会显示持仓浮动盈亏。")
        return

    spec = load_json(run_dir / "spec.json")
    table, rebalance, total = position_table(run_dir, snapshot, quotes)
    st.markdown(f"**持仓浮动（自 {rebalance.date()} 调仓起）**")
    if table.empty:
        st.caption("当前无持仓。")
    else:
        st.dataframe(table, use_container_width=True, hide_index=True, height=220)
        col1, col2 = st.columns(2)
        col1.metric("组合浮动（权重加权）", f"{total:+.2%}")
        col2.metric("持仓数", len(table))

    targets = today_targets(spec, snapshot)
    current = set(table["code"]) if not table.empty else set()
    st.markdown("**下一交易日信号预览**（按最新收盘数据计算，未计入审计）")
    if targets:
        new = [code for code in targets if code not in current]
        st.write(f"目标：{', '.join(targets)}" + (f"　新增：{', '.join(new)}" if new else "　与当前持仓一致"))
    else:
        st.caption("数据不足，无法计算。")

    closes = pd.DataFrame({code: frame["close"] for code, frame in snapshot.items()}).tail(90)
    import plotly.graph_objects as go  # lazy import

    norm = closes / closes.iloc[0]
    fig = go.Figure()
    for code in norm.columns:
        fig.add_trace(go.Scatter(x=norm.index, y=norm[code], name=code, mode="lines", line=dict(width=1.6)))
    fig.update_layout(
        template="streamlit",
        title=dict(text="近 90 个交易日走势（归一化，起点 = 1）", font=dict(size=15)),
        height=330,
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", y=-0.2),
        yaxis_title="归一化",
        xaxis=dict(
            type="date",
            range=[norm.index.min(), norm.index.max()],
            fixedrange=False,
            showgrid=False,
        ),
        hovermode="x unified",
    )
    st.plotly_chart(fig, use_container_width=True)


def render() -> None:
    st.subheader("盯盘")
    auto = st.toggle("自动刷新（20 秒）", value=True)
    st.caption("刷新只更新行情与浮动，不触发回测，也不写入审计账本。")
    if auto:
        st.fragment(run_every=20)(_render_panel)()
    else:
        _render_panel()
