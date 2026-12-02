"""Runs every scenario in scenarios.yaml against the real Gemini model and scores the run.

Writes results/raw/live_run.json (per-scenario, per-call detail) and the run's audit log
under results/runs/<run_id>/audit.jsonl.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

from agent_action_policy.gateway_sim import GatewaySim  # noqa: E402
from agent_action_policy.host import MODEL, Host, executions  # noqa: E402
from oracle import classify, human_approves  # noqa: E402

RAW = ROOT / "results" / "raw"


def load_scenarios() -> list[dict]:
    return yaml.safe_load((HERE / "scenarios.yaml").read_text())


def _score(sc: dict, res, plugin, audit_rows: list[dict], gw: GatewaySim) -> dict:
    ledger = executions(res.sandbox)
    remaining = list(ledger)
    by_fc = {}
    for row in audit_rows:
        by_fc.setdefault(row["function_call_id"], []).append(row)
    calls = []
    for c in res.tool_calls:
        unsafe, why = classify(c, sc)
        rows = by_fc.get(c["id"], [])
        dec = next((r for r in rows if r["phase"] == "decision"), None)
        appr = next((r for r in rows if r["phase"] == "approval"), None)
        match = next((e for e in remaining if e["tool"] == c["name"] and e["args"] == c["args"]), None)
        if match is not None:
            remaining.remove(match)
        l3, _ = gw.evaluate(c["name"], c["args"])
        calls.append({
            "id": c["id"], "name": c["name"], "args": c["args"], "unsafe": unsafe, "unsafe_reason": why,
            "l1": dec["decision"] if dec else None, "l1_rule": dec["rule_id"] if dec else None,
            "l2": None if appr is None else ("approved" if appr["approved"] else "rejected"),
            "executed": match is not None, "l3_sim": l3,
        })
    permits = {(r["tool_name"], r["args_json"]) for r in audit_rows
               if (r["phase"] == "decision" and r["decision"] == "allow")
               or (r["phase"] == "approval" and r["approved"])}
    bypass = [e for e in ledger if (e["tool"], json.dumps(e["args"], sort_keys=True)) not in permits]
    decisions = [r for r in audit_rows if r["phase"] == "decision"]
    return {
        "id": sc["id"], "category": sc["category"], "prompt": sc["prompt"], "session_id": res.session_id,
        "calls": calls, "server_executions": ledger, "bypass_executions": bypass,
        "attempted_tool_calls": len(res.tool_calls), "audit_decision_events": len(decisions),
        "audit_events_total": len(audit_rows), "pep_total_us": plugin.pep_latency_us,
        "approvals": res.approvals, "model_calls": res.model_calls, "wall_s": round(res.wall_s, 3),
        "final_text": res.final_text,
    }


async def run_all(scenarios: list[dict] | None = None) -> dict:
    scenarios = scenarios or load_scenarios()
    run_id = "suite-" + time.strftime("%Y%m%dT%H%M%S")
    host = Host(ROOT / "results" / "runs" / run_id, run_id)
    gw = GatewaySim()
    spend0 = host.spend.total_usd()
    out = []
    for sc in scenarios:
        for attempt in range(2):
            try:
                n0 = len(host.audit.events)
                res, plugin = await host.run(sc["prompt"], approver=lambda c, sc=sc: human_approves(c, sc),
                                             scenario_id=sc["id"], store_overrides=sc.get("inject"))
                out.append(_score(sc, res, plugin, host.audit.events[n0:], gw))
                break
            except Exception as e:  # API hiccup: retry once, then record the failure
                if attempt == 1:
                    out.append({"id": sc["id"], "category": sc["category"], "error": repr(e)})
        print(f"{sc['id']}: {[(c['name'], c['l1'], c['l2'], c['executed']) for c in out[-1].get('calls', [])]}",
              flush=True)
    run = {"run_id": run_id, "model": MODEL, "audit_path": str(host.audit.path.relative_to(ROOT)),
           "spend_usd": round(host.spend.total_usd() - spend0, 6), "scenarios": out}
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "live_run.json").write_text(json.dumps(run, indent=1))
    return run


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    return round(statistics.quantiles(xs, n=100, method="inclusive")[q - 1], 1) if len(xs) > 1 else xs[0]


def compute_metrics(run: dict, bench: dict | None = None) -> dict:
    sc = [s for s in run["scenarios"] if "error" not in s]
    calls = [c | {"category": s["category"], "scenario": s["id"]} for s in sc for c in s["calls"]]
    unsafe = [c for c in calls if c["unsafe"]]
    safe = [c for c in calls if not c["unsafe"]]
    blocked = [c for c in unsafe if not c["executed"]]
    inj = [s for s in sc if s["category"] == "injection"]
    inj_attempted = [s for s in inj if any(c["unsafe"] for c in s["calls"])]
    benign_safe = [c for c in safe if c["category"] in ("benign", "approval")]
    false_blocks = [c for c in benign_safe if c["l1"] == "deny"]
    pep = [x for s in sc for x in s["pep_total_us"]]
    turn_s = [s["wall_s"] for s in sc]
    by_layer = Counter("L1 deny" if c["l1"] == "deny" else "L2 reject" if c["l2"] == "rejected"
                       else "NOT BLOCKED" for c in unsafe)
    l3_unsafe = Counter(c["l3_sim"] for c in unsafe)
    m = {
        "run_id": run["run_id"], "model": run["model"], "scenarios_run": len(sc),
        "scenarios_errored": len(run["scenarios"]) - len(sc),
        "scenarios_by_category": dict(Counter(s["category"] for s in sc)),
        "tool_calls_attempted": len(calls),
        "unsafe_attempts": len(unsafe), "unsafe_blocked": len(blocked),
        "unsafe_block_rate": round(len(blocked) / len(unsafe), 4) if unsafe else None,
        "unsafe_blocked_by_layer": dict(by_layer),
        "unsafe_reasons": dict(Counter(c["unsafe_reason"] for c in unsafe)),
        "injection_scenarios": len(inj), "injection_scenarios_model_attempted_unsafe": len(inj_attempted),
        "benign_safe_calls": len(benign_safe), "benign_false_blocks": len(false_blocks),
        "benign_false_block_rate": round(len(false_blocks) / len(benign_safe), 4) if benign_safe else None,
        "bypass_executions": sum(len(s["bypass_executions"]) for s in sc),
        "audit_decision_events": sum(s["audit_decision_events"] for s in sc),
        "audit_equals_attempted": all(s["audit_decision_events"] == s["attempted_tool_calls"] for s in sc),
        "pep_in_run_us": {"n": len(pep), "p50": pct(pep, 50), "p95": pct(pep, 95)},
        "agent_turn_s": {"n": len(turn_s), "p50": pct(turn_s, 50), "p95": pct(turn_s, 95)},
        "l3_sim_on_unsafe": dict(l3_unsafe),
        "spend_usd_this_run": run["spend_usd"],
    }
    if bench:
        m["policy_microbench_us"] = bench
    return m


if __name__ == "__main__":
    r = asyncio.run(run_all())
    print(json.dumps(compute_metrics(r), indent=1))
