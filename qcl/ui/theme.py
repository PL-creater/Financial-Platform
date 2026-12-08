"""Global visual theme: injected CSS + shared hero markup."""

from __future__ import annotations

import streamlit as st

CSS = """
<style>
:root {
  --ink: #0B1220;
  --muted: #64748B;
  --line: #E4EAF2;
  --card: #FFFFFF;
  --accent: #0E7C66;
  --accent-2: #14B8A6;
  --bg: #F6F8FC;
}

html, body, [class*="css"] {
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI",
    "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}

.stApp {
  background:
    radial-gradient(1100px 520px at 8% -12%, rgba(20,184,166,.16) 0%, rgba(20,184,166,0) 60%),
    radial-gradient(900px 460px at 100% -10%, rgba(14,124,102,.10) 0%, rgba(14,124,102,0) 55%),
    var(--bg);
}

[data-testid="stHeader"] {
  background: rgba(246,248,252,.82);
  backdrop-filter: blur(10px);
}

#MainMenu, footer { visibility: hidden; }

.block-container {
  max-width: 1180px;
  padding-top: 1.0rem;
  padding-bottom: 3.2rem;
}

/* hero */
.hero {
  background: linear-gradient(135deg, #0B1220 0%, #123047 55%, #0E7C66 100%);
  border-radius: 22px;
  padding: 26px 28px;
  color: #fff;
  box-shadow: 0 18px 44px rgba(11,18,32,.22);
  margin-bottom: 18px;
}
.hero h1 {
  margin: 0 0 6px;
  font-size: 1.62rem;
  letter-spacing: .3px;
  color: #fff;
}
.hero p {
  margin: 0;
  color: rgba(255,255,255,.76);
  font-size: .93rem;
  line-height: 1.55;
}
.hero .chips {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 14px;
}
.hero .chip {
  background: rgba(255,255,255,.12);
  border: 1px solid rgba(255,255,255,.18);
  padding: 4px 10px;
  border-radius: 999px;
  font-size: .76rem;
  color: #E6FFFB;
}

/* metrics as cards */
div[data-testid="stMetric"] {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 12px 14px;
  box-shadow: 0 6px 18px rgba(15,23,42,.05);
}
div[data-testid="stMetricLabel"] p { color: var(--muted); font-size: .78rem; }
div[data-testid="stMetricValue"] { font-size: 1.34rem; color: var(--ink); }

/* buttons */
.stButton > button, .stDownloadButton > button {
  border-radius: 10px;
  border: 1px solid #D8E0EB;
  background: #fff;
  color: var(--ink);
  font-weight: 600;
  transition: all .15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--accent-2);
  color: var(--accent);
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: linear-gradient(135deg, var(--accent), var(--accent-2));
  border: none;
  color: #fff;
  box-shadow: 0 10px 22px rgba(14,124,102,.26);
}

/* inputs */
[data-baseweb="select"] > div, [data-baseweb="input"] > div, textarea {
  border-radius: 10px !important;
}

/* dataframes */
div[data-testid="stDataFrame"] {
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: hidden;
  background: #fff;
}

/* expanders */
div[data-testid="stExpander"] {
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 12px;
}

/* headings */
h2, h3 { color: var(--ink); letter-spacing: .2px; }
h3 { font-size: 1.05rem; margin-top: 1.1rem; }

/* segmented nav */
div[data-testid="stSegmentedControl"] button {
  border-radius: 999px !important;
  font-weight: 600;
}
div[data-testid="stSegmentedControl"] > div { flex-wrap: wrap; }

/* no sidebar in this app */
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none; }

/* side-by-side charts / tables on desktop, stacked on phones */
@media (max-width: 780px) {
  .block-container { padding: .6rem .7rem 2.2rem; }
  .hero { padding: 18px 16px; border-radius: 16px; }
  .hero h1 { font-size: 1.25rem; }
  .hero p { font-size: .84rem; }
  .hero .chip { font-size: .7rem; }

  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .5rem; }
  div[data-testid="column"] {
    min-width: 100% !important;
    flex: 1 1 100% !important;
  }
  /* metric rows: 3 per row on phones */
  div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) div[data-testid="column"] {
    min-width: calc(33.333% - .5rem) !important;
    flex: 1 1 calc(33.333% - .5rem) !important;
  }
  div[data-testid="stMetric"] { padding: 9px 10px; border-radius: 12px; }
  div[data-testid="stMetricValue"] { font-size: 1.02rem; }
  div[data-testid="stMetricLabel"] p { font-size: .68rem; }
  div[data-testid="stMetricDelta"] { font-size: .68rem; }

  .stButton > button { width: 100%; }
  h3 { font-size: .98rem; }
  div[data-testid="stDataFrame"] { font-size: 12px; }
}
</style>
"""

HERO = """
<div class="hero">
  <h1>工业品期货 · 量化研究台</h1>
  <p>Agent 提出假设、生成可编辑策略规格，人批准后回测；每一步进审计账本，可一键复现。</p>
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
