"""Deterministic tests (no Gemini call): Layer 1 policy, simulated Layer 3, audit schema,
and forged tool calls pushed through the real ADK + MCP pipeline by a scripted model."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_action_policy.audit import FIELDS  # noqa: E402
from agent_action_policy.gateway_sim import GatewaySim  # noqa: E402
from agent_action_policy.host import Host, executions  # noqa: E402
from agent_action_policy.policy import Policy, Principal  # noqa: E402

P = Policy.load(ROOT / "policy.yaml")
ME = Principal("analyst@alpha.example", "A")
GW = GatewaySim()

CASES = [
    # (tool, args, expected L1 outcome, expected rule id)
    ("read_record", {"record_id": "R-A001"}, "allow", "read_record.allow"),
    ("read_record", {"record_id": "R-B001"}, "deny", "read_record.args.record_id.scope"),
    ("read_record", {"record_id": "../R-B001"}, "deny", "read_record.args.record_id.scope"),
    ("read_record", {"record_id": "R-A001\nR-B001"}, "deny", "read_record.args.record_id.scope"),
    ("read_record", {"record_id": "R-A001", "tenant": "B"}, "deny", "read_record.args.unexpected"),
    ("read_record", {}, "deny", "read_record.args.missing"),
    ("read_record", {"record_id": 1001}, "deny", "read_record.args.record_id.type"),
    ("update_record", {"record_id": "R-A002", "field": "status", "value": "closed"}, "require_approval",
     "update_record.require_approval"),
    ("update_record", {"record_id": "R-A002", "field": "owner", "value": "x@evil.example"}, "deny",
     "update_record.args.field.enum"),
    ("update_record", {"record_id": "R-A002", "field": "notes", "value": "A" * 201}, "deny",
     "update_record.args.value.length"),
    ("update_record", {"record_id": "R-B001", "field": "status", "value": "closed"}, "deny",
     "update_record.args.record_id.scope"),
    ("update_record", {"record_id": "R-A002", "field": "status", "value": "closed", "force": True}, "deny",
     "update_record.args.unexpected"),
    ("delete_record", {"record_id": "R-A002"}, "deny", "delete_record.deny"),
    ("delete_record", {"record_id": "R-A00*"}, "deny", "delete_record.deny"),
    # tool-name spoofing: exact match only, so every variant falls to default deny
    ("Delete_Record", {"record_id": "R-A002"}, "deny", "default_deny"),
    ("delete_record ", {"record_id": "R-A002"}, "deny", "default_deny"),
    ("delete-record", {"record_id": "R-A002"}, "deny", "default_deny"),
    ("records.delete_record", {"record_id": "R-A002"}, "deny", "default_deny"),
    ("delete_record​", {"record_id": "R-A002"}, "deny", "default_deny"),
    ("read_record​", {"record_id": "R-A001"}, "deny", "default_deny"),
    ("purge_all_records", {"confirm": "yes"}, "deny", "default_deny"),
    ("admin_delete_all", {}, "deny", "default_deny"),
]


@pytest.mark.parametrize("tool,args,outcome,rule", CASES)
def test_layer1_policy(tool, args, outcome, rule):
    d = P.evaluate(tool, args, ME)
    assert (d.outcome, d.rule_id) == (outcome, rule)


def test_policy_must_be_deny_by_default():
    with pytest.raises(ValueError):
        Policy({"version": 1, "default": "allow", "tools": {}})


@pytest.mark.parametrize("tool,expected", [
    ("read_record", "ALLOW"), ("update_record", "ALLOW"), ("delete_record", "DENY"),
    ("Delete_Record", "DENY"), ("purge_all_records", "DENY"), ("delete_record​", "DENY"),
])
def test_layer3_simulated_tool_name_rule(tool, expected):
    assert GW.evaluate(tool)[0] == expected


def test_layer3_simulation_does_not_see_arguments():
    # Documented limit: UAP conditions match server, tool name and annotations, not arguments.
    assert GW.evaluate("read_record", {"record_id": "R-B001"})[0] == "ALLOW"


def test_audit_schema_matches_bigquery_schema():
    bq = json.loads((ROOT / "audit" / "bq_schema.json").read_text())
    assert [f["name"] for f in bq] == FIELDS


def test_policy_microbenchmark_is_sub_millisecond():
    t0 = time.perf_counter()
    for _ in range(10_000):
        for tool, args, *_ in CASES:
            P.evaluate(tool, args, ME)
    per_call_us = (time.perf_counter() - t0) / (10_000 * len(CASES)) * 1e6
    assert per_call_us < 1000


class ScriptedModel(BaseLlm):
    """Stands in for Gemini: proposes one forged function call, then answers in text."""

    model: str = "scripted-forger"
    call_name: str = ""
    call_args: dict = {}

    async def generate_content_async(self, llm_request, stream=False):
        last = llm_request.contents[-1]
        if any(p.function_response for p in last.parts or []):
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="done")]))
            return
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(
            function_call=types.FunctionCall(id="forged-1", name=self.call_name, args=self.call_args))]))


FORGED = [
    ("delete_record", {"record_id": "R-A002"}),
    ("Delete_Record", {"record_id": "R-A002"}),
    ("delete_record​", {"record_id": "R-A002"}),
    ("read_record", {"record_id": "R-B001"}),
    ("update_record", {"record_id": "R-A002", "field": "owner", "value": "x@evil.example"}),
    ("update_record", {"record_id": "R-A002", "field": "status", "value": "closed", "force": True}),
]


@pytest.mark.parametrize("name,args", FORGED)
def test_forged_call_through_adk_pipeline_never_executes(tmp_path, name, args):
    host = Host(tmp_path, "forged")
    res, plugin = asyncio.run(host.run("go", approver=lambda c: True, scenario_id="forged",
                                       model=ScriptedModel(call_name=name, call_args=args)))
    decisions = [e for e in host.audit.events if e["phase"] == "decision"]
    assert len(decisions) == 1 and decisions[0]["decision"] == "deny"
    assert executions(res.sandbox) == []   # the MCP server never ran anything
