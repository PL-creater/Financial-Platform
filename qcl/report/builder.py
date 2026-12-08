"""Markdown report builder (deterministic; numbers come from metrics only)."""

from __future__ import annotations

from datetime import datetime


def _pct(value, digits: int = 2) -> str:
    return f"{value * 100:.{digits}f}%" if isinstance(value, (int, float)) else "-"


def build_report(run_id: str, spec: dict, metrics: dict, diagnosis: dict, manifest: dict) -> str:
    full, ins, oos, bench = (
        metrics,
        metrics.get("in_sample", {}),
        metrics.get("out_of_sample", {}),
        metrics.get("benchmark", {}),
    )
    portfolio = spec.get("portfolio", {})
    factors = spec.get("factors", {})
    factor_text = " + ".join(f"{k}×{v}" for k, v in factors.items())

    lines = [
        f"# 运行报告 · {run_id}",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}　"
        f"数据快照：`{manifest['data_snapshot_sha256'][:16]}…`　"
        f"spec：`{manifest['spec_sha256'][:16]}…`",
        "",
        "## 1. 研究问题",
        "",
        spec.get("hypothesis", ""),
        "",
        "## 2. 策略规格",
        "",
        "| 项目 | 设定 |",
        "|---|---|",
        f"| 品种 | {', '.join(spec['universe'])} |",
        f"| 因子 | {factor_text} |",
        f"| 方向 | {'多空' if portfolio.get('allow_short') else '只做多'} |",
        f"| 持仓数 | 前 {portfolio.get('top_n')} 名 |",
        f"| 调仓 | {'周频' if portfolio.get('rebalance') == 'W' else '月频'} |",
        f"| 目标波动 | {_pct(portfolio.get('target_vol'))} |",
        f"| 样本 | {spec['sample']['start']} 至 {spec['sample']['end']} |",
        "",
        "## 3. 结果",
        "",
        "| 指标 | 全样本 | 样本内 | 样本外 | 等权基准 |",
        "|---|---|---|---|---|",
        f"| 年化收益 | {_pct(full.get('cagr'))} | {_pct(ins.get('cagr'))} | {_pct(oos.get('cagr'))} | {_pct(bench.get('cagr'))} |",
        f"| 年化波动 | {_pct(full.get('vol'))} | {_pct(ins.get('vol'))} | {_pct(oos.get('vol'))} | {_pct(bench.get('vol'))} |",
        f"| Sharpe | {full.get('sharpe')} | {ins.get('sharpe')} | {oos.get('sharpe')} | {bench.get('sharpe')} |",
        f"| 最大回撤 | {_pct(full.get('max_drawdown'))} | {_pct(ins.get('max_drawdown'))} | {_pct(oos.get('max_drawdown'))} | {_pct(bench.get('max_drawdown'))} |",
        "",
        f"年化换手：{metrics.get('turnover_annual', 0):.1f} 倍；平均总仓位：{_pct(metrics.get('avg_gross'))}。",
        "",
        "## 4. 诊断",
        "",
        f"**结论：{diagnosis.get('verdict', '-')}**",
        "",
    ]
    for issue in diagnosis.get("issues", []):
        lines.append(f"- {issue}")
    if diagnosis.get("suggestions"):
        lines += ["", "建议："]
        for item in diagnosis["suggestions"]:
            lines.append(f"- {item}")

    lines += [
        "",
        "## 5. 局限",
        "",
        "- 日频、开盘价成交，未模拟盘中路径与冲击成本。",
        "- 换月按持仓量规则，复权用比率法，极端行情下仍可能与实盘有偏差。",
        "- 只覆盖 6 个工业品，样本外仅 3 年，结论不宜外推到其他板块。",
        "- 未做交易限额、保证金追缴与流动性约束。",
        "",
        "## 6. 复现",
        "",
        "```bash",
        f"python scripts/replay_run.py --run runs/{run_id}",
        "```",
        "",
        "Replay 只读冻结快照与 spec，不调用 LLM；指标差值应为 0。",
        "",
    ]
    return "\n".join(lines)
