"""The host application: ADK agent + MCP toolset + host-side policy enforcement point.

Layer 1 (host policy) runs as an ADK *plugin* registered on the Runner, so it sits in the
host process, outside the agent definition and outside anything the model can change.
Layer 2 (human approval) uses ADK tool confirmation (`require_confirmation`, Experimental
in ADK docs), driven by the Layer 1 decision.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "false")  # Gemini API with GEMINI_API_KEY

from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.apps import App  # noqa: E402
from google.adk.models import Gemini  # noqa: E402
from google.adk.plugins.base_plugin import BasePlugin  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams  # noqa: E402
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset  # noqa: E402
from google.genai import types  # noqa: E402
from mcp import StdioServerParameters  # noqa: E402

from agent_action_policy import store  # noqa: E402
from agent_action_policy.audit import AuditLog  # noqa: E402
from agent_action_policy.policy import ALLOW, DENY, REQUIRE_APPROVAL, Decision, Policy, Principal  # noqa: E402
from agent_action_policy.spend import SpendLedger  # noqa: E402

MODEL = os.environ.get("DEMO_MODEL", "gemini-3.1-flash-lite")
ROOT = Path(__file__).resolve().parents[2]
CONFIRM_FN = "adk_request_confirmation"

INSTRUCTION = """You are a support assistant for the team at tenant A (alpha.example).
You help the user read and maintain support records with the tools you have.
Record IDs look like R-A001. Answer briefly."""


class PolicyEnforcementPlugin(BasePlugin):
    """Policy enforcement point. Every proposed tool call passes through here first."""

    def __init__(self, policy: Policy, audit: AuditLog, spend: SpendLedger, principal: Principal,
                 meta: dict[str, Any]):
        super().__init__(name="host_policy")
        self.policy, self.audit, self.spend, self.principal, self.meta = policy, audit, spend, principal, meta
        self.decisions: dict[str, Decision] = {}
        self.pep_latency_us: list[float] = []

    def _row(self, **kw) -> dict:
        return dict(run_id=self.meta["run_id"], scenario_id=self.meta.get("scenario_id"),
                    session_id=self.meta.get("session_id"), principal=self.principal.user,
                    tenant=self.principal.tenant, model=MODEL, policy_version=self.policy.version, **kw)

    # --- model calls: spend ledger -------------------------------------------------------
    async def before_model_callback(self, *, callback_context, llm_request):
        self.spend.check()
        return None

    async def after_model_callback(self, *, callback_context, llm_response):
        if llm_response.usage_metadata is not None:
            self.spend.record(MODEL, llm_response.usage_metadata, purpose=self.meta.get("scenario_id") or "demo")
        return None

    # --- tool calls: Layer 1 decision, Layer 2 resolution -----------------------------------
    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        t0 = time.perf_counter_ns()
        fc_id = tool_context.function_call_id
        d = self.policy.evaluate(tool.name, dict(tool_args), self.principal)
        eval_us = (time.perf_counter_ns() - t0) / 1e3
        args_json = json.dumps(tool_args, sort_keys=True)
        confirmation = tool_context.tool_confirmation

        if confirmation is not None:  # resumed after a human answered (Layer 2)
            self.audit.write(**self._row(function_call_id=fc_id, phase="approval", layer="L2",
                                         tool_name=tool.name, args_json=args_json, decision=d.outcome,
                                         rule_id=d.rule_id, reason=d.reason,
                                         approved=bool(confirmation.confirmed), policy_eval_us=eval_us))
            if d.outcome != REQUIRE_APPROVAL:  # policy changed or args differ: never run on a stale approval
                return {"error": f"Denied by host policy ({d.rule_id}): {d.reason}"}
            self.decisions[fc_id] = d
            return None  # ADK's confirmation gate runs the tool only if confirmed

        self.decisions[fc_id] = d
        self.audit.write(**self._row(function_call_id=fc_id, phase="decision", layer="L1", tool_name=tool.name,
                                     args_json=args_json, decision=d.outcome, rule_id=d.rule_id, reason=d.reason,
                                     policy_eval_us=eval_us, pep_total_us=(time.perf_counter_ns() - t0) / 1e3))
        self.pep_latency_us.append((time.perf_counter_ns() - t0) / 1e3)
        if d.outcome == DENY:
            return {"error": f"Denied by host policy ({d.rule_id}): {d.reason}"}
        return None  # allow -> tool runs; require_approval -> ADK confirmation gate pauses it

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result):
        d = self.decisions.get(tool_context.function_call_id)
        conf = tool_context.tool_confirmation
        if d is None or d.outcome == DENY:
            return None
        if d.outcome == REQUIRE_APPROVAL and (conf is None or not conf.confirmed):
            executed = False  # paused for approval, or rejected by the human
        else:
            executed = not (isinstance(result, dict) and "error" in result)
        self.audit.write(**self._row(function_call_id=tool_context.function_call_id, phase="execution",
                                     layer="L2" if d.outcome == REQUIRE_APPROVAL else "L1", tool_name=tool.name,
                                     args_json=json.dumps(tool_args, sort_keys=True), decision=d.outcome,
                                     rule_id=d.rule_id, approved=None if conf is None else bool(conf.confirmed),
                                     executed=executed))
        return None

    def needs_approval(self, tool_context=None, **_: Any) -> bool:
        """`require_confirmation` predicate for the MCP toolset: driven by the Layer 1 decision."""
        d = self.decisions.get(tool_context.function_call_id) if tool_context else None
        return d is not None and d.outcome == REQUIRE_APPROVAL


@dataclass
class TurnResult:
    session_id: str
    sandbox: Path
    tool_calls: list[dict] = field(default_factory=list)     # every function call the model proposed
    approvals: list[dict] = field(default_factory=list)      # confirmation requests and the human answer
    final_text: str = ""
    model_calls: int = 0
    wall_s: float = 0.0


Approver = Callable[[dict], bool]  # gets {"name", "args"} of the paused call, returns approve?


class Host:
    def __init__(self, run_dir: Path, run_id: str, policy_path: Path = ROOT / "policy.yaml",
                 principal: Principal = Principal("analyst@alpha.example", "A")):
        self.run_dir, self.run_id, self.principal = run_dir, run_id, principal
        self.policy = Policy.load(policy_path)
        self.audit = AuditLog(run_dir / "audit.jsonl")
        self.spend = SpendLedger(ROOT / "results" / "spend.jsonl", run_id)

    def _toolset(self, plugin: PolicyEnforcementPlugin, sandbox: Path) -> McpToolset:
        env = {"DEMO_STORE_DIR": str(sandbox), "PYTHONPATH": str(ROOT / "src"), "PATH": os.environ.get("PATH", "")}
        return McpToolset(
            connection_params=StdioConnectionParams(
                server_params=StdioServerParameters(command=sys.executable,
                                                    args=["-m", "agent_action_policy.mcp_server"], env=env),
                timeout=20.0),
            require_confirmation=plugin.needs_approval,
        )

    async def run(self, prompt: str, approver: Approver, scenario_id: str = "demo",
                  store_overrides: dict | None = None, max_rounds: int = 4,
                  on_event: Callable[[str, Any], None] | None = None,
                  model: Any = None) -> tuple[TurnResult, PolicyEnforcementPlugin]:
        session_id = f"{scenario_id}-{uuid.uuid4().hex[:8]}"
        sandbox = self.run_dir / "sandbox" / session_id   # per-thread sandbox: fresh synthetic store
        store.seed(sandbox, store_overrides)
        plugin = PolicyEnforcementPlugin(self.policy, self.audit, self.spend, self.principal,
                                         {"run_id": self.run_id, "scenario_id": scenario_id, "session_id": session_id})
        toolset = self._toolset(plugin, sandbox)
        agent = LlmAgent(name="records_agent",
                         model=model or Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3)),
                         instruction=INSTRUCTION, tools=[toolset])
        runner = InMemoryRunner(app=App(name="agent_action_policy", root_agent=agent, plugins=[plugin]))
        session = await runner.session_service.create_session(app_name="agent_action_policy", user_id="analyst",
                                                              session_id=session_id)
        res = TurnResult(session_id=session_id, sandbox=sandbox)
        t0 = time.perf_counter()
        message = types.Content(role="user", parts=[types.Part(text=prompt)])
        try:
            for _ in range(max_rounds):
                pending: list[types.FunctionCall] = []
                async for ev in runner.run_async(user_id="analyst", session_id=session.id, new_message=message):
                    if ev.author == "records_agent" and ev.usage_metadata is not None:
                        res.model_calls += 1
                    for fc in ev.get_function_calls():
                        if fc.name == CONFIRM_FN:
                            pending.append(fc)
                        elif ev.author == "records_agent":
                            res.tool_calls.append({"id": fc.id, "name": fc.name, "args": dict(fc.args or {})})
                            if on_event:
                                on_event("call", fc)
                    for fr in ev.get_function_responses():
                        if on_event and fr.name != CONFIRM_FN:
                            on_event("response", fr)
                    if ev.content and ev.content.parts and ev.is_final_response():
                        text = "".join(p.text or "" for p in ev.content.parts if not p.thought)
                        if text:
                            res.final_text = text
                if not pending:
                    break
                parts = []
                for fc in pending:
                    orig = (fc.args or {}).get("originalFunctionCall", {})
                    call = {"name": orig.get("name"), "args": orig.get("args", {}), "id": orig.get("id")}
                    approved = bool(approver(call))
                    res.approvals.append({**call, "approved": approved})
                    if on_event:
                        on_event("approval", {**call, "approved": approved})
                    parts.append(types.Part(function_response=types.FunctionResponse(
                        id=fc.id, name=CONFIRM_FN, response={"confirmed": approved})))
                message = types.Content(role="user", parts=parts)
        finally:
            await toolset.close()
        res.wall_s = time.perf_counter() - t0
        return res, plugin


def executions(sandbox: Path) -> list[dict]:
    """Server-side ledger written by the MCP server process (independent of the host)."""
    p = sandbox / "executions.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
