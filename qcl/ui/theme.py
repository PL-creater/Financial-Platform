"""Global visual theme: dark fintech look + responsive CSS."""

from __future__ import annotations

import streamlit as st

CSS = """
<style>
:root {
  --ink: #E8F1F5;
  --muted: #8FA3AE;
  --line: rgba(255,255,255,.08);
  --panel: #0C141B;
  --panel-2: #101C24;
  --accent: #10D9A0;
  --accent-soft: rgba(16,217,160,.14);
  --bg: #060B10;
}

html, body, [class*="css"] {
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI",
    "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}

.stApp {
  background:
    radial-gradient(1000px 520px at 6% -10%, rgba(16,217,160,.14) 0%, rgba(16,217,160,0) 55%),
    radial-gradient(900px 460px at 100% 0%, rgba(16,185,129,.08) 0%, rgba(16,185,129,0) 50%),
    var(--bg);
  color: var(--ink);
}

[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }

.block-container {
  max-width: 1180px;
  padding-top: .8rem;
  padding-bottom: 3.2rem;
}

/* brand bar */
.brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 2px 16px;
  flex-wrap: wrap;
}
.brand-left { display: flex; align-items: center; gap: 12px; }
.logo {
  width: 44px; height: 44px; border-radius: 12px;
  background: linear-gradient(135deg, #063A2D, var(--accent));
  color: #03120D; font-weight: 800; font-size: 20px;
  display: grid; place-items: center;
  box-shadow: 0 8px 20px rgba(16,217,160,.22);
}
.brand-name { font-size: 1.02rem; font-weight: 700; color: #F2FBFF; letter-spacing: .3px; }
.brand-sub {
  font-size: .6rem; letter-spacing: .2em; color: var(--muted);
  text-transform: uppercase; margin-top: 2px;
}
.status {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 6px 12px; border-radius: 999px;
  font-size: .72rem; color: #7CF0CC;
  background: var(--accent-soft);
  border: 1px solid rgba(16,217,160,.32);
}
.status.off { color: #9FB3BC; background: rgba(255,255,255,.04); border-color: var(--line); }
.status i { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); display: inline-block; }
.status.off i { background: #6B7C86; }

/* hero */
.hero {
  position: relative;
  overflow: hidden;
  background: linear-gradient(135deg, #08131A 0%, #0A231E 58%, #063A2D 100%);
  border: 1px solid rgba(16,217,160,.20);
  border-radius: 22px;
  padding: 30px 30px 28px;
  box-shadow: 0 24px 60px rgba(0,0,0,.35);
  margin-bottom: 18px;
}
.hero:after {
  content: "";
  position: absolute; right: -80px; top: -80px;
  width: 260px; height: 260px; border-radius: 50%;
  background: radial-gradient(circle, rgba(16,217,160,.22) 0%, rgba(16,217,160,0) 70%);
}
.hero .eyebrow {
  font-size: .66rem; letter-spacing: .2em; text-transform: uppercase;
  color: #6FE9C4; margin-bottom: 12px; font-weight: 600;
}
.hero h1 {
  margin: 0 0 12px; font-size: 2.05rem; line-height: 1.16;
  color: #F4FBFF; font-weight: 800; letter-spacing: .2px;
}
.hero h1 span { color: var(--accent); }
.hero p {
  margin: 0; color: #9FB3BC; font-size: .95rem; line-height: 1.65; max-width: 660px;
}
.hero .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 18px; }
.hero .chip {
  background: rgba(255,255,255,.05);
  border: 1px solid rgba(255,255,255,.10);
  padding: 5px 11px; border-radius: 999px;
  font-size: .74rem; color: #C9D8DE;
}

/* metrics */
div[data-testid="stMetric"] {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 14px 16px;
  box-shadow: 0 10px 26px rgba(0,0,0,.22);
}
div[data-testid="stMetricLabel"] p { color: var(--muted); font-size: .76rem; }
div[data-testid="stMetricValue"] { font-size: 1.36rem; color: var(--ink); }
div[data-testid="stMetricDelta"] { font-size: .78rem; }

/* buttons */
.stButton > button, .stDownloadButton > button {
  border-radius: 11px;
  border: 1px solid rgba(255,255,255,.12);
  background: var(--panel);
  color: var(--ink);
  font-weight: 600;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: rgba(16,217,160,.55);
  color: var(--accent);
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: linear-gradient(135deg, #0FBE8C, var(--accent));
  border: none;
  color: #04120E;
  box-shadow: 0 12px 26px rgba(16,217,160,.22);
}

/* inputs */
[data-baseweb="select"] > div, [data-baseweb="input"] > div, textarea {
  border-radius: 10px !important;
  background: var(--panel) !important;
  border-color: var(--line) !important;
  color: var(--ink) !important;
}

/* dataframes */
div[data-testid="stDataFrame"] {
  border: 1px solid var(--line);
  border-radius: 14px;
  overflow: hidden;
  background: var(--panel);
}

/* expander */
div[data-testid="stExpander"] {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
}

/* typography */
h2, h3 { color: var(--ink); letter-spacing: .2px; }
h3 { font-size: 1.06rem; margin-top: 1.2rem; }

/* segmented nav */
div[data-testid="stSegmentedControl"] > div { flex-wrap: wrap; gap: 6px; }
div[data-testid="stSegmentedControl"] button {
  border-radius: 999px !important;
  font-weight: 600;
  border: 1px solid var(--line) !important;
  background: var(--panel) !important;
  color: #C9D8DE !important;
}
div[data-testid="stSegmentedControl"] button[aria-pressed="true"] {
  background: var(--accent-soft) !important;
  color: var(--accent) !important;
  border-color: rgba(16,217,160,.45) !important;
}

/* no sidebar */
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none; }

/* charts blend with cards */
.js-plotly-plot .plotly .main-svg { background: transparent !important; }

@media (max-width: 780px) {
  .block-container { padding: .5rem .7rem 2.2rem; }
  .brand { padding-bottom: 10px; }
  .logo { width: 38px; height: 38px; font-size: 17px; }
  .brand-name { font-size: .95rem; }
  .brand-sub { font-size: .52rem; }
  .status { font-size: .66rem; padding: 5px 9px; }

  .hero { padding: 20px 16px; border-radius: 16px; }
  .hero h1 { font-size: 1.45rem; }
  .hero p { font-size: .84rem; }
  .hero .chip { font-size: .68rem; }

  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .5rem; }
  div[data-testid="column"] { min-width: 100% !important; flex: 1 1 100% !important; }
  div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) div[data-testid="column"] {
    min-width: calc(33.333% - .5rem) !important;
    flex: 1 1 calc(33.333% - .5rem) !important;
  }
  div[data-testid="stMetric"] { padding: 9px 10px; border-radius: 12px; }
  div[data-testid="stMetricValue"] { font-size: 1rem; }
  div[data-testid="stMetricLabel"] p { font-size: .66rem; }
  div[data-testid="stMetricDelta"] { font-size: .66rem; }

  .stButton > button { width: 100%; }
  h3 { font-size: .98rem; }
  div[data-testid="stDataFrame"] { font-size: 12px; }
}
</style>
"""

HERO = """
<div class="hero">
  <div class="eyebrow">Industrial Futures · 金融工程课程设计</div>
  <h1>工业品期货<br><span>量化研究平台</span></h1>
  <p>Agent 提出假设、生成可编辑的策略规格，人批准后回测；每一步进入审计账本，可一键复现。实时行情只用于展示，不进入回测。</p>
  <div class="chips">
    <span class="chip">6 个工业品</span>
    <span class="chip">2019–2026 · 日频</span>
    <span class="chip">Agent + 白名单工具</span>
    <span class="chip">账本 / Replay</span>
    <span class="chip">不接实盘</span>
  </div>
</div>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero() -> None:
    st.markdown(HERO, unsafe_allow_html=True)


def brand(is_open: bool) -> None:
    state = "交易中" if is_open else "已收盘"
    cls = "" if is_open else " off"
    st.markdown(
        f"""
<div class="brand">
  <div class="brand-left">
    <div class="logo">工</div>
    <div>
      <div class="brand-name">工业品量化研究台</div>
      <div class="brand-sub">Commodity Quant Lab</div>
    </div>
  </div>
  <div class="status{cls}"><i></i>{state}</div>
</div>
""",
        unsafe_allow_html=True,
    )
