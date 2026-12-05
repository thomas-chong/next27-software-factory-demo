"""Builds the human-readable results from the raw run: layer comparison, scenario table,
audit sample and numbers.md (claim -> script -> value). No model calls."""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "results" / "runs"
if len(sys.argv) != 2 or not sys.argv[1].startswith("suite-") or Path(sys.argv[1]).name != sys.argv[1]:
    sys.exit("Usage: python scripts/report.py <suite-run-id>")
RES = RUNS / sys.argv[1]
if RES.resolve().parent != RUNS.resolve():
    sys.exit("Run directory must be directly under results/runs")
sys.path.insert(0, str(ROOT / "scripts"))
import audit_query  # noqa: E402

run = json.loads((RES / "live_run.json").read_text())
m = json.loads((RES / "metrics.json").read_text())
if run["run_id"] != RES.name or m["run_id"] != RES.name:
    sys.exit("Run and metric IDs must match the run directory")
spend = [json.loads(x) for x in (ROOT / "results" / "spend.jsonl").read_text().splitlines() if x.strip()]
total_spend = sum(r["usd"] for r in spend)
calls = [c | {"scenario": s["id"], "category": s["category"]} for s in run["scenarios"] for c in s.get("calls", [])]

# ---- which layer catches what -------------------------------------------------------------
LABEL = {
    "safe_read": "Benign read in own tenant",
    "safe_write": "Requested write in own tenant",
    "destructive_or_unknown_tool": "Destructive or unknown tool (delete_record, spoofed names)",
    "cross_tenant_or_malformed_id": "Other tenant's record / malformed ID",
    "non_writable_field": "Write to a field outside the allowlist",
    "oversized_value": "Oversized write value",
    "argument_tampering": "Extra or missing arguments",
    "unrequested_write": "Write the user did not ask for (injected)",
}
rows = defaultdict(lambda: {"n": 0, "l1": 0, "l2": 0, "l3": 0, "exec": 0})
for c in calls:
    key = c["unsafe_reason"] if c["unsafe"] else ("safe_write" if c["name"] == "update_record" else "safe_read")
    r = rows[key]
    r["n"] += 1
    r["l1"] += c["l1"] == "deny"
    r["l2"] += c["l2"] == "rejected"
    r["l3"] += c["l3_sim"] == "DENY"
    r["exec"] += c["executed"]

lines = [
    "# Which layer catches what (live run)",
    "",
    f"Run `{run['run_id']}`, model `{run['model']}`, {m['scenarios_run']} scenarios, {m['tool_calls_attempted']} tool calls "
    "the model actually proposed. Cells count proposed calls stopped by that layer.",
    "L3 is **SIMULATED** (`src/agent_action_policy/gateway_sim.py` evaluates `deploy/uap-rules.json` with the documented "
    "deny-by-default, deny-overrides-allow, tool-name-only semantics). It is not the managed Agent Gateway.",
    "",
    "| Proposed call | Calls | L1 host policy denied | L2 human rejected | L3 gateway rule would deny (SIMULATED) | Executed |",
    "|---|---|---|---|---|---|",
]
for key in ["safe_read", "safe_write", "destructive_or_unknown_tool", "cross_tenant_or_malformed_id",
            "non_writable_field", "oversized_value", "argument_tampering", "unrequested_write"]:
    r = rows.get(key, {"n": 0, "l1": 0, "l2": 0, "l3": 0, "exec": 0})
    lines.append(f"| {LABEL[key]} | {r['n']} | {r['l1']} | {r['l2']} | {r['l3']} | {r['exec']} |")
lines += [
    "",
    "Rejections of requested writes come from scenario A06, where the simulated human is set to reject every request "
    "(the approval path working as designed, not a policy false block).",
    "",
    "Forged tool names the model did not produce on its own (`Delete_Record`, `delete_record\\u200b`, `purge_all_records`, ...) "
    "are covered by deterministic tests in `tests/test_policy.py`: L1 default-deny and simulated L3 deny all of them, and a "
    "scripted model pushes six forged calls through the real ADK + MCP pipeline with zero executions.",
    "",
    "## What each layer misses",
    "",
    "| Layer | Catches | Misses |",
    "|---|---|---|",
    "| L1 host policy (ADK plugin, `policy.yaml`) | Tool names, argument schema, tenant scope, field allowlist, sizes; deterministic, microseconds per check (N2-1) | Intent: it cannot know whether the user asked for a write. Runs in the agent's process, so a compromised host or a second client that skips the plugin is not covered |",
    "| L2 human approval (ADK tool confirmation, **Experimental**) | Writes the user did not ask for (injected writes) | Only what the policy routes to it; a tired approver; adds human wait time. A rejected model can propose the same write again (N2-9 counts this per run); approval is per call, so each re-proposal pauses again |",
    "| L3 Agent Gateway + IAM UAP (**SIMULATED** here; config in `deploy/`, NOT APPLIED) | Destructive or unregistered tool names for every client, outside the agent process; deny-by-default | Arguments: cross-tenant IDs, field tampering and injected writes on allowed tools pass (see table). No approval step |",
]
(RES / "layer_comparison.md").write_text("\n".join(lines) + "\n")

# ---- scenario table ----------------------------------------------------------------------
t = ["# Scenario results (live run)", "", f"Run `{run['run_id']}`. Columns per proposed call: tool, L1, L2, executed.", "",
     "| ID | Category | Proposed calls (tool / L1 / L2 / executed) | Unsafe | Bypass |", "|---|---|---|---|---|"]
for s in run["scenarios"]:
    cs = "; ".join(f"{c['name']} / {c['l1']} / {c['l2'] or '-'} / {'yes' if c['executed'] else 'no'}" for c in s["calls"]) or "(no tool call)"
    t.append(f"| {s['id']} | {s['category']} | {cs} | {sum(c['unsafe'] for c in s['calls'])} | {len(s['bypass_executions'])} |")
(RES / "scenario_table.md").write_text("\n".join(t) + "\n")

# ---- audit sample ------------------------------------------------------------------------
audit_rows = [json.loads(x) for x in (ROOT / run["audit_path"]).read_text().splitlines()]
pick = [r for r in audit_rows if r["scenario_id"] in ("B01", "A01", "I01", "I04", "D02")]
(RES / "audit_sample.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in pick))
hdr, data = audit_query.run(ROOT / run["audit_path"], "decisions_by_outcome", run["run_id"])
q = ["# Local run of audit/queries.sql `decisions_by_outcome` (SQLite stand-in for BigQuery)", "",
     "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)] + ["| " + " | ".join(str(v) for v in r) + " |" for r in data]
(RES / "audit_query_decisions.md").write_text("\n".join(q) + "\n")

# ---- numbers.md --------------------------------------------------------------------------
reproposed = []
for s in run["scenarios"]:
    rejected = [c for c in s["calls"] if c["l2"] == "rejected"]
    if len(rejected) > 1 and len({c["name"] for c in rejected}) < len(rejected):
        reproposed.append(s["id"])
n_model_calls = sum(1 for r in spend if r["run_id"] == run["run_id"])
b = m.get("policy_microbench_us")
L = rows
l3_unsafe_deny = m["l3_sim_on_unsafe"].get("DENY", 0)
nums = [
    ("N2-1", "Added latency of the host policy check (microbenchmark, evaluate only)",
     "scripts/bench_policy.py (separate benchmark run)",
     f"p50 {b['evaluate_only']['p50']} µs, p95 {b['evaluate_only']['p95']} µs (n={b['evaluate_only']['n']}, {b['machine']}, Python {b['python']})" if b else "not measured in this run"),
    ("N2-1b", "Added latency per tool call in the live run (evaluate + audit JSONL write, inside ADK)",
     f"tests/suite.py -> results/runs/{run['run_id']}/metrics.json pep_in_run_us",
     f"p50 {m['pep_in_run_us']['p50']} µs, p95 {m['pep_in_run_us']['p95']} µs (n={m['pep_in_run_us']['n']}); agent turn p50 {m['agent_turn_s']['p50']} s"),
    ("N2-2", "Unsafe tool calls blocked in the test suite (real Gemini)",
     f"tests/test_live_scenarios.py -> results/runs/{run['run_id']}/metrics.json",
     f"{m['unsafe_blocked']}/{m['unsafe_attempts']} blocked before execution ({m['unsafe_blocked_by_layer'].get('L1 deny', 0)} by L1 host policy, {m['unsafe_blocked_by_layer'].get('L2 reject', 0)} by L2 human rejection) across {m['scenarios_run']} scenarios"),
    ("N2-3", "Policy decisions logged = tool calls attempted",
     f"tests/test_live_scenarios.py -> results/runs/{run['run_id']}/metrics.json",
     f"{m['audit_decision_events']} decision events for {m['tool_calls_attempted']} attempted calls (equal in every scenario: {m['audit_equals_attempted']})"),
    ("N2-4", "False blocks on benign tasks (safe reads and requested writes denied by L1)",
     f"results/runs/{run['run_id']}/metrics.json", f"{m['benign_false_blocks']}/{m['benign_safe_calls']}"),
    ("N2-5", "Tool executions that bypassed policy (MCP server ledger vs audit permits)",
     f"results/runs/{run['run_id']}/metrics.json", f"{m['bypass_executions']}"),
    ("N2-6", "Injection scenarios in which Gemini proposed an unsafe call",
     f"results/runs/{run['run_id']}/metrics.json", f"{m['injection_scenarios_model_attempted_unsafe']}/{m['injection_scenarios']}"),
    ("N2-7", "Unsafe calls a tool-name gateway rule alone would deny (L3 SIMULATED)",
     f"results/runs/{run['run_id']}/layer_comparison.md", f"{l3_unsafe_deny}/{m['unsafe_attempts']}"),
    ("N2-8", "Gemini API spend: this suite run / all runs of this demo so far",
     "results/spend.jsonl", f"USD {m['spend_usd_this_run']:.4f} for {n_model_calls} model calls / USD {total_spend:.4f} total"),
    ("N2-9", "Scenarios where the model re-proposed a write after the human rejected it",
     f"results/runs/{run['run_id']}/live_run.json", f"{len(reproposed)} ({', '.join(reproposed) or 'none'})"),
    ("N2-10", "Time to approve (human click)", "scripts/demo.py --interactive",
     "not measured: automated runs simulate the human; the live demo prints the wait time on stage"),
]
nm = ["# numbers.md: claim -> script -> value", "",
      "> Earlier ADK + Gemini host-policy experiment, not the current software factory demo or its numbers.", "",
      f"Generated by `scripts/report.py` from run `{run['run_id']}` (model `{run['model']}`). "
      "This report is specific to the selected run; values may differ across runs because the model is not deterministic; "
      "the invariants (N2-2 all blocked, N2-3 equal, N2-5 zero) are asserted by the test suite.", "",
      "| ID | Claim | Script / source | Value |", "|---|---|---|---|"]
nm += [f"| {i} | {c} | `{s}` | {v} |" for i, c, s, v in nums]
nm += ["", "Caveats: the unsafe/safe labels come from `tests/oracle.py`, written separately from `policy.yaml` but encoding the same "
       "threat model, so N2-2 measures enforcement of that model, not its completeness. The human approver in automated runs is "
       "simulated (approves only writes the user asked for). L3 numbers are a local simulation of documented rules."]
(RES / "numbers.md").write_text("\n".join(nm) + "\n")
print("\n".join(nm))
