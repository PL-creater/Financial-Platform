# 工业品期货量化研究台

在线访问（主）：**https://financial-platform-2.onrender.com**
备用：https://web-production-e54f89d6.up.railway.app （Railway 试用约至 2027-01-07）

Render 免费实例空闲会休眠，首次打开需等 30–60 秒唤醒；无需登录密码。

金融工程课程作业原型：用 Agent 组织一次**可演示、可审计、可复现**的量化研究，不接实盘、不保证盈利。

- 标的：6 个工业品期货（RB、I、CU、AL、TA、MA），日频，2019-07 至 2026-12。
- Agent：Researcher 出 3 个候选 spec → 人工批准 → 回测 → Critic 诊断 → 报告。
- 只允许 6 个白名单工具，spec 过 JSON 校验，不能自由写代码。
- 每次运行产出 `ledger.jsonl`（逐事件账本）、`manifest.json`（哈希/版本）、`report.md`；`Replay` 重跑指标差值必须为 0。
- 可信度诊断：null test（打乱信号 30 次看 p 值）+ 参数网格（回看期 × 持仓数）。
- 盯盘页：实时报价 20 秒自动刷新、持仓浮动盈亏、异动提醒（日内 2.5%、穿越 60 日均线、持仓量变化）、下一交易日信号预览。
- 首次打开会自动载入一条预置运行（`data/demo_run`），结果页和审计页不会是空白。
- 实时行情只用于展示与今日信号预览，不参与回测。
- 界面为浅色金融看板风格，移动端做了断点适配（指标 3 列、卡片单列、图表自适应）。

## 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

没有 LLM key 时自动进入离线模式（规则版 Researcher/Critic），页面会标注模式。

## 目录

```
app.py                 入口 + 头图 + 导航
qcl/ui/theme.py        全局样式与移动端断点
qcl/data/              快照、逐合约换月复权、实时行情
qcl/backtest.py        回测引擎、指标、基准
qcl/agent/             spec 校验、工具、LLM、编排
qcl/audit/             账本、manifest、replay
qcl/ui/                研究台 / 盯盘 / 结果 / 审计
data/snapshot/         冻结数据（含 rolls.csv、quality.json）
runs/<run_id>/         每次运行的完整档案
scripts/               建快照、跑 Agent、replay
tests/                 19 个单测
```

## 一次演示（约 3 分钟）

1. 研究台输入问题，点“让 Agent 生成候选”——出现 3 个 spec。
2. 选一个、改一个参数，点“批准并回测”。
3. 结果页看净值、回撤、样本内外、诊断。
4. 审计页展开任意一次工具调用，点 Replay，确认 0 差异。
5. 下载报告。

## 部署

当前部署在 Railway：

1. GitHub 仓库连到 Railway（`Procfile` + `runtime.txt` 已就绪）。
2. 环境变量只需 `PYTHON_VERSION=3.12`；如需真实 LLM 再加 `DEEPSEEK_API_KEY`。
3. 启动命令：`python -m streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`。

## 已知限制

- 开盘价成交，未模拟盘中路径与冲击成本；换月用比率复权。
- 样本外只有 3 年，6 个品种，结论不宜外推。
- 免费实例冷启动约 30–60 秒。
