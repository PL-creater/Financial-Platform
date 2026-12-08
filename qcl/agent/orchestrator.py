"""Deterministic orchestration around the LLM: a small, auditable state machine.

Two-step API so the UI can insert the human approval gate:

    state = orch.start(question)          # propose 3 candidates, open a run
    result = orch.execute(state, spec)    # approve -> backtest -> critique -> report
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

from ..audit.ledger import Ledger, digest
from ..audit.manifest import build_manifest
from ..report.builder import build_report
from . import llm
from .spec import default_spec, validate_spec
from .tools import Tools, ToolError

RESEARCHER_PROMPT = """你是商品期货量化研究员。根据用户问题，给出 3 个可回测的策略候选。
只输出 JSON：{"candidates":[{"name":"...","hypothesis":"...","factors":{"mom60":0.5,"mom20":0.25,"ma60":0.25},"portfolio":{"allow_short":false,"top_n":2,"rebalance":"M","target_vol":0.1},"rationale":"..."}]}
约束：因子只能从 mom60/mom20/ma60 中选；rebalance 只能是 W 或 M；top_n 1-3；target_vol 0.05-0.2。
全部用中文输出，不要输出代码，不要输出多余文字。"""

CRITIC_PROMPT = """你是量化策略评审。输入是一次回测的指标 JSON，输出 JSON：
{"verdict":"可信|存疑","issues":["..."],"suggestions":["..."]}
必须检查：样本外是否衰减、是否跑赢等权基准、换手与成本、回撤。不要编造数字。全部用中文输出。"""


def _prompt_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class Orchestrator:
    def __init__(
        self,
        root: Path,
        question: str,
        *,
        offline: bool | None = None,
        approve: bool = True,
        model: str | None = None,
    ):
        self.root = Path(root)
        self.snapshot_dir = self.root / "data" / "snapshot"
        self.question = question.strip()
        self.approve = approve
        cfg = llm.load_config()
        self.offline = offline if offline is not None else cfg is None
        self.model = model or (cfg["model"] if cfg else None)

    # -- agents ----------------------------------------------------------
    def _offline_candidates(self) -> list[dict]:
        base = default_spec()
        variants = [
            (
                "工业品动量（只做多，月频）",
                "月频调仓、只做多，能避开空头腿的拖累，同时保留趋势收益。",
                {"allow_short": False, "rebalance": "M"},
            ),
            (
                "工业品动量（多空对称，月频）",
                "截面动量在多空两端都应有效，做空弱势品种可对冲板块 beta。",
                {"allow_short": True, "rebalance": "M"},
            ),
            (
                "工业品动量（只做多，周频）",
                "周频更快捕捉趋势切换，但换手与成本更高。",
                {"allow_short": False, "rebalance": "W"},
            ),
        ]
        out = []
        for name, hypothesis, portfolio in variants:
            spec = json.loads(json.dumps(base))
            spec["name"] = name
            spec["hypothesis"] = hypothesis
            spec["portfolio"].update(portfolio)
            out.append({**spec, "rationale": hypothesis})
        return out

    def _live_candidates(self) -> tuple[list[dict], dict]:
        messages = [
            {"role": "system", "content": RESEARCHER_PROMPT},
            {"role": "user", "content": f"研究问题：{self.question}"},
        ]
        data, meta = llm.chat_json(messages, temperature=0.7)
        candidates = []
        for item in data.get("candidates", [])[:3]:
            spec = default_spec()
            spec["name"] = str(item.get("name", "候选"))[:60]
            spec["hypothesis"] = str(item.get("hypothesis", self.question))
            spec["factors"] = item.get("factors") or spec["factors"]
            spec["portfolio"].update(item.get("portfolio") or {})
            if not validate_spec(spec):
                spec["rationale"] = str(item.get("rationale", ""))
                candidates.append(spec)
        if not candidates:
            raise ValueError("LLM returned no valid candidates")
        return candidates, meta

    def _propose(self) -> tuple[list[dict], dict]:
        if self.offline:
            return self._offline_candidates(), {"mode": "offline", "model": None}
        try:
            candidates, meta = self._live_candidates()
            return candidates, {"mode": "live", **meta}
        except Exception as exc:  # noqa: BLE001 - degrade gracefully
            return self._offline_candidates(), {
                "mode": "offline_fallback",
                "model": self.model,
                "error": str(exc)[:300],
            }

    def _offline_critique(self, metrics: dict) -> dict:
        full = metrics
        ins = metrics.get("in_sample", {})
        oos = metrics.get("out_of_sample", {})
        bench = metrics.get("benchmark", {})
        issues: list[str] = []

        if oos.get("sharpe", 0) < ins.get("sharpe", 0) - 0.3:
            issues.append(
                f"样本外明显衰减：IS Sharpe {ins.get('sharpe')} → OOS {oos.get('sharpe')}"
            )
        if full.get("sharpe", 0) < bench.get("sharpe", 0) * 0.9:
            issues.append(
                f"未跑赢等权基准：策略 Sharpe {full.get('sharpe')} vs 基准 {bench.get('sharpe')}"
            )
        if abs(full.get("sharpe", 0) - bench.get("sharpe", 0)) <= 0.15:
            issues.append("与等权基准风险调整后收益接近，超额收益不显著")
        if metrics.get("turnover_annual", 0) > 12:
            issues.append(f"换手偏高：年化 {metrics.get('turnover_annual'):.1f} 倍，成本敏感")
        if full.get("max_drawdown", 0) < -0.25:
            issues.append(f"回撤偏大：{full.get('max_drawdown'):.2%}")
        if not issues:
            issues.append("样本内外表现稳定，未发现明显问题")

        verdict = (
            "可信"
            if (oos.get("sharpe", 0) >= 0.3 and metrics.get("turnover_annual", 0) <= 15)
            else "存疑"
        )
        return {
            "verdict": verdict,
            "issues": issues,
            "suggestions": [
                "把样本外起点前移一年，检查结论是否依赖单一行情",
                "对 mom60 的 45/60/90 日参数做敏感性网格",
                "把成本提高到 2 倍，观察 Sharpe 是否翻负",
            ],
        }

    def _critique(self, metrics: dict) -> tuple[dict, dict]:
        if self.offline:
            return self._offline_critique(metrics), {"mode": "offline", "model": None}
        try:
            messages = [
                {"role": "system", "content": CRITIC_PROMPT},
                {"role": "user", "content": json.dumps(metrics, ensure_ascii=False)},
            ]
            data, meta = llm.chat_json(messages, temperature=0.2)
            out = {
                "verdict": str(data.get("verdict", "存疑")),
                "issues": [str(x) for x in data.get("issues", [])][:6],
                "suggestions": [str(x) for x in data.get("suggestions", [])][:4],
            }
            if not out["issues"]:
                raise ValueError("empty critique")
            return out, {"mode": "live", **meta}
        except Exception as exc:  # noqa: BLE001
            return self._offline_critique(metrics), {
                "mode": "offline_fallback",
                "model": self.model,
                "error": str(exc)[:300],
            }

    # -- lifecycle -------------------------------------------------------
    def start(self, question: str | None = None) -> dict:
        if question:
            self.question = question.strip()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_id = f"{stamp}-{digest(self.question)[:6]}"
        run_dir = self.root / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        ledger = Ledger(run_dir / "ledger.jsonl", run_id)
        ledger.append(
            "run_started",
            "system",
            question=self.question,
            mode="offline" if self.offline else "live",
        )
        ledger.state("PROPOSING", "agent:researcher")

        candidates, meta = self._propose()
        ledger.append(
            "llm_call",
            "agent:researcher",
            mode=meta["mode"],
            model=meta.get("model"),
            prompt_id="researcher_v1",
            prompt_sha256=_prompt_hash(RESEARCHER_PROMPT),
            tokens_in=meta.get("tokens_in"),
            tokens_out=meta.get("tokens_out"),
            latency_ms=meta.get("latency_ms"),
        )
        for cand in candidates:
            ledger.append(
                "candidate",
                "agent:researcher",
                name=cand["name"],
                rationale=cand.get("rationale", ""),
            )

        (run_dir / "question.txt").write_text(self.question, encoding="utf-8")
        (run_dir / "candidates.json").write_text(
            json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (run_dir / "agent_meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {
            "run_id": run_id,
            "run_dir": run_dir,
            "candidates": candidates,
            "meta": meta,
            "question": self.question,
        }

    def execute(self, state: dict, spec: dict, *, approve: bool = True) -> dict:
        run_dir = Path(state["run_dir"])
        run_id = state["run_id"]
        meta = state["meta"]
        ledger = Ledger(run_dir / "ledger.jsonl", run_id)
        tools = Tools(run_dir, ledger, self.snapshot_dir)

        errors = validate_spec(spec)
        if errors:
            ledger.error("validate_spec", "; ".join(errors))
            raise ToolError("; ".join(errors))

        (run_dir / "spec.json").write_text(
            json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        ledger.state("SPEC_READY", "agent:researcher", spec_sha256=digest(spec))

        if not (approve and self.approve):
            ledger.state("REJECTED", "human")
            return {"run_id": run_id, "run_dir": run_dir, "rejected": True}

        ledger.append("approval", "human", spec_sha256=digest(spec), note="approved by user")
        ledger.state("APPROVED", "human")

        started = time.time()
        tools.run_backtest(spec)
        ledger.state("DIAGNOSING", "agent:critic")

        metrics = tools.get_metrics()
        diagnosis, critic_meta = self._critique(metrics)
        ledger.append(
            "llm_call",
            "agent:critic",
            mode=critic_meta["mode"],
            model=critic_meta.get("model"),
            prompt_id="critic_v1",
            prompt_sha256=_prompt_hash(CRITIC_PROMPT),
            tokens_in=critic_meta.get("tokens_in"),
            tokens_out=critic_meta.get("tokens_out"),
        )
        ledger.append("diagnosis", "agent:critic", **diagnosis)
        (run_dir / "diagnosis.json").write_text(
            json.dumps(diagnosis, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        manifest = build_manifest(
            run_dir,
            self.snapshot_dir,
            spec,
            agent_mode=meta["mode"],
            model=meta.get("model"),
            extra={
                "question": self.question,
                "duration_ms": round((time.time() - started) * 1000),
            },
        )

        ledger.state("REPORTED", "agent:reporter")
        report = build_report(run_id, spec, metrics, diagnosis, manifest)
        tools.write_report(report)

        ledger.state("DONE", "system", duration_ms=round((time.time() - started) * 1000))
        ledger.append("run_finished", "system", status="ok")

        return {
            "run_id": run_id,
            "run_dir": run_dir,
            "spec": spec,
            "metrics": metrics,
            "diagnosis": diagnosis,
            "agent_mode": meta["mode"],
        }

    def run(self, question: str | None = None) -> dict:
        state = self.start(question)
        return self.execute(state, state["candidates"][0])
