"""Audit events as JSONL rows whose columns match audit/bq_schema.json (BigQuery table)."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FIELDS = [
    "event_id", "ts", "run_id", "scenario_id", "session_id", "principal", "tenant",
    "function_call_id", "phase", "layer", "tool_name", "args_json", "decision", "rule_id",
    "reason", "approved", "executed", "policy_eval_us", "pep_total_us", "model", "policy_version",
]


class AuditLog:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.events: list[dict] = []

    def write(self, **row: Any) -> dict:
        event = {k: None for k in FIELDS}
        event.update(row)
        event["event_id"] = uuid.uuid4().hex
        event["ts"] = datetime.now(timezone.utc).isoformat()
        unknown = set(event) - set(FIELDS)
        if unknown:
            raise KeyError(f"audit fields not in schema: {unknown}")
        line = json.dumps(event, sort_keys=True)
        with self._lock, self.path.open("a") as f:
            f.write(line + "\n")
        self.events.append(event)
        return event
