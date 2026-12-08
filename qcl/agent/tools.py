"""Whitelisted tools the Agent may call.  Everything is logged."""

from __future__ import annotations

import json
import time
from pathlib import Path

from ..audit.ledger import digest
from ..backtest import config_from_spec, load_snapshot, run_backtest
from ..data.live import fetch_live
from .spec import FACTOR_IDS, default_spec, validate_spec


class ToolError(ValueError):
    pass


FACTOR_CATALOG = [
    {"id": "mom60", "name": "60 日动量", "description": "收盘价 60 日收益率", "range": [-1, 1]},
    {"id": "mom20", "name": "20 日动量", "description": "收盘价 20 日收益率", "range": [-1, 1]},
    {"id": "ma60", "name": "均线趋势", "description": "收盘价 / 60 日均线 - 1", "range": [-1, 1]},
]


class Tools:
    def __init__(self, run_dir: Path, ledger, snapshot_dir: Path):
        self.run_dir = Path(run_dir)
        self.ledger = ledger
        self.snapshot_dir = Path(snapshot_dir)
        self._panel = None

    # -- helpers ---------------------------------------------------------
    def _get_panel(self):
        if self._panel is None:
            self._panel = load_snapshot(self.snapshot_dir)
        return self._panel

    def _call(self, name: str, args: dict, fn, actor: str = "agent"):
        started = time.perf_counter()
        try:
            result = fn()
        except Exception as exc:
            self.ledger.error(name, str(exc), actor=actor)
            raise
        latency = (time.perf_counter() - started) * 1000
        self.ledger.tool_call(name, args, result, latency, actor=actor)
        return result

    # -- tools -----------------------------------------------------------
    def list_factors(self) -> list[dict]:
        return self._call("list_factors", {}, lambda: FACTOR_CATALOG)

    def build_spec(
        self,
        hypothesis: str,
        factors: dict | None = None,
        portfolio: dict | None = None,
        universe: list[str] | None = None,
        name: str | None = None,
    ) -> dict:
        def make():
            spec = default_spec()
            spec["hypothesis"] = hypothesis
            if name:
                spec["name"] = name
            if factors:
                spec["factors"] = {k: float(v) for k, v in factors.items()}
            if portfolio:
                spec["portfolio"].update(portfolio)
            if universe:
                spec["universe"] = list(universe)
            errors = validate_spec(spec)
            if errors:
                raise ToolError("; ".join(errors))
            return spec

        args = {"hypothesis": hypothesis, "factors": factors, "portfolio": portfolio}
        return self._call("build_spec", args, make, actor="agent:researcher")

    def run_backtest(self, spec: dict) -> dict:
        def execute():
            result = run_backtest(self._get_panel(), config_from_spec(spec))
            (self.run_dir / "spec.json").write_text(
                json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            result["equity"].to_csv(self.run_dir / "equity.csv", header=True)
            result["benchmark"].to_csv(self.run_dir / "benchmark.csv", header=True)
            result["weights"].to_csv(self.run_dir / "weights.csv")
            result["trades"].to_csv(self.run_dir / "trades.csv", index=False)
            (self.run_dir / "metrics.json").write_text(
                json.dumps(result["metrics"], ensure_ascii=False, indent=2), encoding="utf-8"
            )
            m = result["metrics"]
            return {
                "sharpe": m["sharpe"],
                "cagr": m["cagr"],
                "max_drawdown": m["max_drawdown"],
                "oos_sharpe": m["out_of_sample"]["sharpe"],
            }

        args = {"spec_sha256": digest(spec), "name": spec.get("name")}
        return self._call("run_backtest", args, execute)

    def get_metrics(self) -> dict:
        return self._call(
            "get_metrics",
            {},
            lambda: json.loads((self.run_dir / "metrics.json").read_text(encoding="utf-8")),
        )

    def get_live_quotes(self) -> list[dict]:
        def quotes():
            frame = fetch_live()
            return frame.to_dict(orient="records")

        return self._call("get_live_quotes", {}, quotes)

    def write_report(self, markdown: str) -> str:
        def write():
            path = self.run_dir / "report.md"
            path.write_text(markdown, encoding="utf-8")
            return str(path)

        return self._call("write_report", {"chars": len(markdown)}, write, actor="agent:reporter")
