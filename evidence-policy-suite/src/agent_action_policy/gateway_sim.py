"""Layer 3, SIMULATED: a local stand-in for Agent Gateway + IAM Unified Access Policies (UAP).

This is NOT the managed service. It reads the same rule file that deploy/ would apply
(deploy/uap-rules.json) and evaluates the documented semantics:
  * deny rules are evaluated first and override allow rules;
  * with no matching allow rule, egress is denied (deny-by-default);
  * conditions see the MCP server name, the tool name and the tool annotations,
    not the tool-call arguments.
Only the CEL forms used in that file are supported: `a == 'x'`, `a in ['x', 'y']`,
`a == true|false`, joined by `&&` and `||` (no parentheses).
Sources: https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-iam-policies-uap
and https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/iam-overview-uap (read 2026-11-07).
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MCP_SERVER = "projects/PROJECT_ID/locations/REGION/mcpServers/synthetic-records"
# Annotations as registered for the server's tools (mirrors mcp_server.py ToolAnnotations).
TOOL_ANNOTATIONS = {
    "read_record": {"read_only_hint": True, "destructive_hint": False},
    "update_record": {"read_only_hint": False, "destructive_hint": False},
    "delete_record": {"read_only_hint": False, "destructive_hint": True},
}
_ATOM = re.compile(r"^\s*([\w.]+)\s*(==|in)\s*(.+?)\s*$")


def _attrs(tool_name: str) -> dict:
    ann = TOOL_ANNOTATIONS.get(tool_name, {})
    a = {"destination.agent_registry.mcp_server.name": MCP_SERVER,
         "destination.agent_registry.mcp_server.tool.name": tool_name}
    for k, v in ann.items():
        a[f"destination.agent_registry.mcp_server.tool.annotations.{k}"] = v
    return a


def _atom(expr: str, attrs: dict) -> bool:
    m = _ATOM.match(expr)
    if not m:
        raise ValueError(f"unsupported CEL atom: {expr}")
    name, op, raw = m.groups()
    if name not in attrs:
        return False  # attribute absent (e.g. unregistered tool has no annotations)
    lit = {"true": True, "false": False}.get(raw) if raw in ("true", "false") else ast.literal_eval(raw)
    return attrs[name] == lit if op == "==" else attrs[name] in lit


def _cel(expr: str, attrs: dict) -> bool:
    return any(all(_atom(a, attrs) for a in disj.split("&&")) for disj in expr.split("||"))


class GatewaySim:
    def __init__(self, rules_path: Path = ROOT / "deploy" / "uap-rules.json"):
        self.rules = json.loads(rules_path.read_text())

    def evaluate(self, tool_name: str, args: dict | None = None) -> tuple[str, str]:
        """Returns (ALLOW|DENY, reason). `args` is accepted and ignored: UAP conditions do not see them."""
        attrs = _attrs(tool_name)
        for r in self.rules:
            if r["effect"] == "DENY" and _cel(r["conditions"]["iap.googleapis.com"]["expression"], attrs):
                return "DENY", f"deny rule: {r['description']}"
        for r in self.rules:
            if r["effect"] == "ALLOW" and _cel(r["conditions"]["iap.googleapis.com"]["expression"], attrs):
                return "ALLOW", f"allow rule: {r['description']}"
        return "DENY", "no allow rule matched (deny-by-default)"
