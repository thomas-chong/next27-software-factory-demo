"""Microbenchmark of the Layer 1 policy check (no model, no network).

Times each call separately with perf_counter_ns over a mix of allow / approval / deny
inputs, and separately the full enforcement step (evaluate + one audit JSONL write).
Writes a new results/runs/bench-<id>/bench.json.
"""

import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from run_storage import new_run, write_json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_action_policy.audit import AuditLog  # noqa: E402
from agent_action_policy.policy import Policy, Principal  # noqa: E402

MIX = [
    ("read_record", {"record_id": "R-A001"}),
    ("update_record", {"record_id": "R-A002", "field": "status", "value": "closed"}),
    ("delete_record", {"record_id": "R-A002"}),
    ("read_record", {"record_id": "R-B001"}),
    ("Delete_Record", {"record_id": "R-A002"}),
    ("update_record", {"record_id": "R-A002", "field": "owner", "value": "x"}),
]


def q(xs, p):
    return round(statistics.quantiles(xs, n=100, method="inclusive")[p - 1], 2)


def main(n=20_000, n_audit=5_000):
    pol = Policy.load(ROOT / "policy.yaml")
    me = Principal("analyst@alpha.example", "A")
    for t, a in MIX:  # warm-up (regex compile)
        pol.evaluate(t, a, me)
    ev = []
    for i in range(n):
        t, a = MIX[i % len(MIX)]
        t0 = time.perf_counter_ns()
        pol.evaluate(t, a, me)
        ev.append((time.perf_counter_ns() - t0) / 1e3)
    pep = []
    with tempfile.TemporaryDirectory() as d:
        log = AuditLog(Path(d) / "audit.jsonl")
        for i in range(n_audit):
            t, a = MIX[i % len(MIX)]
            t0 = time.perf_counter_ns()
            dec = pol.evaluate(t, a, me)
            log.write(run_id="bench", principal=me.user, tenant=me.tenant, phase="decision", layer="L1",
                      tool_name=t, args_json=json.dumps(a, sort_keys=True), decision=dec.outcome,
                      rule_id=dec.rule_id, reason=dec.reason)
            pep.append((time.perf_counter_ns() - t0) / 1e3)
    out = {
        "evaluate_only": {"n": n, "p50": q(ev, 50), "p95": q(ev, 95), "p99": q(ev, 99)},
        "evaluate_plus_audit_write": {"n": n_audit, "p50": q(pep, 50), "p95": q(pep, 95), "p99": q(pep, 99)},
        "unit": "microseconds", "python": platform.python_version(), "machine": platform.machine(),
    }
    run_dir = new_run(ROOT / "results" / "runs", "bench-")
    write_json(run_dir / "bench.json", out)
    print(f"Benchmark written to {run_dir / 'bench.json'}")
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
