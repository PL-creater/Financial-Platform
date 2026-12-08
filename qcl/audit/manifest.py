"""Run manifest: everything needed to reproduce a run, hashed."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_hashes(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): file_sha256(path)
        for path in sorted((root / "qcl").rglob("*.py"))
    }


def build_manifest(
    run_dir: Path,
    snapshot_dir: Path,
    spec: dict,
    *,
    agent_mode: str,
    model: str | None,
    extra: dict | None = None,
) -> dict:
    snapshot_meta = json.loads((snapshot_dir / "snapshot.json").read_text(encoding="utf-8"))
    spec_sha = hashlib.sha256(
        json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    manifest = {
        "run_id": run_dir.name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "spec_sha256": spec_sha,
        "data_snapshot_sha256": snapshot_meta["snapshot_sha256"],
        "roll_ledger_sha256": file_sha256(snapshot_dir / "rolls.csv"),
        "python": platform.python_version(),
        "platform": sys.platform,
        "code_sha256": code_hashes(run_dir.parents[1]),
        "agent": {"mode": agent_mode, "model": model},
        "seed": 0,
        **(extra or {}),
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest
