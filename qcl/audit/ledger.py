"""Append-only audit ledger (JSONL, one event per line)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def digest(obj) -> str:
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class Ledger:
    def __init__(self, path: Path, run_id: str):
        self.path = Path(path)
        self.run_id = run_id
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0
        if self.path.exists():
            self._seq = sum(1 for _ in self.path.open("r", encoding="utf-8"))

    def append(self, event: str, actor: str, **fields) -> dict:
        self._seq += 1
        record = {
            "seq": self._seq,
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "run_id": self.run_id,
            "event": event,
            "actor": actor,
            **fields,
        }
        if "args" in record:
            record.setdefault("args_sha256", digest(record["args"]))
        if "result" in record:
            record.setdefault("result_digest", digest(record["result"]))
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        return record

    def state(self, to_state: str, actor: str = "system", **fields) -> dict:
        return self.append("state_transition", actor, to=to_state, **fields)

    def tool_call(self, name: str, args: dict, result, latency_ms: float, actor: str = "agent") -> dict:
        return self.append(
            "tool_call",
            actor,
            tool=name,
            args=args,
            result=result,
            latency_ms=round(latency_ms, 1),
            status="ok",
        )

    def error(self, where: str, message: str, actor: str = "system") -> dict:
        return self.append("error", actor, where=where, error=message, status="error")

    def read(self) -> list[dict]:
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def sha256(self) -> str:
        return hashlib.sha256(self.path.read_bytes()).hexdigest() if self.path.exists() else ""
