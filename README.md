# 工业品期货量化研究台

在线访问：**https://web-production-e54f89d6.up.railway.app**（口令由部署者在 Railway 的 `APP_PASSWORD` 变量设置；未设置时为 `demo-2026`）

金融工程课程作业原型：用 Agent 组织一次**可演示、可审计、可复现**的量化研究，不接实盘、不保证盈利。

- 标的：6 个工业品期货（RB、I、CU、AL、TA、MA），日频，2019-07 至 2026-12。
- Agent：Researcher 出 3 个候选 spec → 人工批准 → 回测 → Critic 诊断 → 报告。
- 只允许 6 个白名单工具，spec 过 JSON 校验，不能自由写代码。
- 每次运行产出 `ledger.jsonl`（逐事件账本）、`manifest.json`（哈希/版本）、`report.md`；`Replay` 重跑指标差值必须为 0。
- 可信度诊断：null test（打乱信号 30 次看 p 值）+ 参数网格（回看期 × 持仓数）。
- 盯盘页：实时报价 20 秒自动刷新、持仓浮动盈亏、异动提醒（日内 2.5%、穿越 60 日均线、持仓量变化）、下一交易日信号预览。
- 首次打开会自动载入一条预置运行（`data/demo_run`），结果页和审计页不会是空白。
- 实时行情只用于展示与今日信号预览，不参与回测。

## 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

默认口令 `demo-2026`（`APP_PASSWORD` 环境变量或 `.streamlit/secrets.toml` 可改）。
没有 LLM key 时自动进入离线模式（规则版 Researcher/Critic），页面会标注模式。

## 目录

```
app.py                 入口 + 口令门
qcl/data/              快照、逐合约换月复权、实时行情
qcl/backtest.py        回测引擎、指标、基准
qcl/agent/             spec 校验、工具、LLM、编排
qcl/audit/             账本、manifest、replay
qcl/ui/                研究台 / 结果 / 审计
data/snapshot/         冻结数据（含 rolls.csv、quality.json）
runs/<run_id>/         每次运行的完整档案
scripts/               建快照、跑 Agent、replay
tests/                 15 个单测
```

## 一次演示（约 3 分钟）

1. 研究台输入问题，点“让 Agent 生成候选”——出现 3 个 spec。
2. 选一个、改一个参数，点“批准并回测”。
3. 结果页看净值、回撤、样本内外、诊断。
4. 审计页展开任意一次工具调用，点 Replay，确认 0 差异。
5. 下载报告。

## 部署（Streamlit Community Cloud）

1. 把本目录推到 GitHub（`vendor/` 与 `.venv/` 不要提交）。
2. share.streamlit.io 新建 app，主文件 `app.py`。
3. Secrets 填 `APP_PASSWORD` 与 `DEEPSEEK_API_KEY`。
4. 打开链接，手机 4G 无痕再验收一次。

## 已知限制

- 开盘价成交，未模拟盘中路径与冲击成本；换月用比率复权。
- 样本外只有 3 年，6 个品种，结论不宜外推。
- 免费实例冷启动约 30–60 秒。
