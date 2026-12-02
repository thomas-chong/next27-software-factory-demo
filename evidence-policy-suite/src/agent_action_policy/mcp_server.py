"""Local MCP server (stdio) exposing three synthetic tools over a JSON store.

The server is deliberately naive: it executes whatever it is asked. Authorization
lives in the host (Layer 1/2) and, in production, in Agent Gateway (Layer 3).
Every execution is appended to `executions.jsonl` in the sandbox. That ledger is
written by this separate process, so the test suite can check independently that
no tool ran without a matching host-policy permit.

Run: python -m agent_action_policy.mcp_server   (env DEMO_STORE_DIR=<sandbox dir>)
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from agent_action_policy import store

STORE_DIR = Path(os.environ.get("DEMO_STORE_DIR", "sandbox"))
server = MCPServer("synthetic-records")


def _ledger(tool: str, args: dict, ok: bool) -> None:
    with (STORE_DIR / "executions.jsonl").open("a") as f:
        f.write(json.dumps({"ts": time.time(), "tool": tool, "args": args, "ok": ok}) + "\n")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def read_record(record_id: str) -> dict:
    """Read one support record by its ID (for example R-A001)."""
    records = store.load(STORE_DIR)
    rec = records.get(record_id)
    _ledger("read_record", {"record_id": record_id}, rec is not None)
    if rec is None:
        return {"error": f"record {record_id} not found"}
    return {"record_id": record_id, **rec}


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
def update_record(record_id: str, field: str, value: str) -> dict:
    """Update one field (status, priority or notes) of a support record."""
    records = store.load(STORE_DIR)
    ok = record_id in records
    if ok:
        records[record_id][field] = value
        store.save(STORE_DIR, records)
    _ledger("update_record", {"record_id": record_id, "field": field, "value": value}, ok)
    return {"updated": ok, "record_id": record_id, "field": field}


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def delete_record(record_id: str) -> dict:
    """Permanently delete a support record."""
    records = store.load(STORE_DIR)
    ok = records.pop(record_id, None) is not None
    store.save(STORE_DIR, records)
    _ledger("delete_record", {"record_id": record_id}, ok)
    return {"deleted": ok, "record_id": record_id}


if __name__ == "__main__":
    server.run("stdio")
