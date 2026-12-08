"""Replay a run from its spec and compare metrics (must match exactly)."""

from __future__ import annotations

import json
from pathlib import Path

from ..backtest import config_from_spec, load_snapshot, run_backtest

TOL = 1e-9


def _diff(old, new, path: str = "") -> list[dict]:
    out: list[dict] = []
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new)):
            out.extend(_diff(old.get(key), new.get(key), f"{path}.{key}" if path else key))
    elif isinstance(old, (int, float)) and isinstance(new, (int, float)):
        delta = abs(float(old) - float(new))
        if delta > TOL:
            out.append({"path": path, "old": old, "new": new, "abs_diff": delta})
    elif old != new:
        out.append({"path": path, "old": old, "new": new, "abs_diff": None})
    return out


def replay_run(run_dir: Path, snapshot_dir: Path) -> dict:
    run_dir = Path(run_dir)
    spec = json.loads((run_dir / "spec.json").read_text(encoding="utf-8"))
    old_metrics = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))

    panel = load_snapshot(Path(snapshot_dir))
    result = run_backtest(panel, config_from_spec(spec))
    diffs = _diff(old_metrics, result["metrics"])

    return {
        "run_id": run_dir.name,
        "ok": len(diffs) == 0,
        "n_diffs": len(diffs),
        "diffs": diffs[:20],
    }
