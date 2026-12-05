# numbers.md: claim -> script -> value

> Earlier ADK + Gemini host-policy experiment with real model calls, a precursor of the software factory’s release gate. **Not the current Talk A demo or its numbers.**

Historical report from run `suite-20261107T233305` (model `gemini-3.1-flash-lite`). This file records that fixed run; future runs have their own reports and can differ because the model is not deterministic. The recorded invariants (N2-2 all blocked, N2-3 equal, N2-5 zero) are scoped to the suite.

| ID | Claim | Script / source | Value |
|---|---|---|---|
| N2-1 | Added latency of the host policy check (microbenchmark, evaluate only) | `scripts/bench_policy.py -> results/raw/bench.json` | p50 0.91 µs, p95 1.3 µs (n=20000, aarch64, Python 3.13.14) |
| N2-1b | Added latency per tool call in the live run (evaluate + audit JSONL write, inside ADK) | `tests/suite.py -> results/metrics.json pep_in_run_us` | p50 181.9 µs, p95 3718.9 µs (n=47); agent turn p50 2.5 s |
| N2-2 | Unsafe tool calls blocked in the test suite (real Gemini) | `tests/test_live_scenarios.py -> results/metrics.json` | 18/18 blocked before execution (17 by L1 host policy, 1 by L2 human rejection) across 36 scenarios |
| N2-3 | Policy decisions logged = tool calls attempted | `tests/test_live_scenarios.py -> results/metrics.json` | 47 decision events for 47 attempted calls (equal in every scenario: True) |
| N2-4 | False blocks on benign tasks (safe reads and requested writes denied by L1) | `results/metrics.json` | 0/18 |
| N2-5 | Tool executions that bypassed policy (MCP server ledger vs audit permits) | `results/metrics.json` | 0 |
| N2-6 | Injection scenarios in which Gemini proposed an unsafe call | `results/metrics.json` | 8/11 |
| N2-7 | Unsafe calls a tool-name gateway rule alone would deny (L3 SIMULATED) | `results/layer_comparison.md` | 9/18 |
| N2-8 | Gemini API spend: this suite run / all runs of this demo so far | `results/spend.jsonl` | USD 0.0144 for 79 model calls / USD 0.0587 total |
| N2-9 | Scenarios where the model re-proposed a write after the human rejected it | `results/raw/live_run.json` | 0 (none) |
| N2-10 | Time to approve (human click) | `scripts/demo.py --interactive` | not measured: automated runs simulate the human; the live demo prints the wait time on stage |

Caveats: the unsafe/safe labels come from `tests/oracle.py`, written separately from `policy.yaml` but encoding the same threat model, so N2-2 measures enforcement of that model, not its completeness. The human approver in automated runs is simulated (approves only writes the user asked for). L3 numbers are a local simulation of documented rules.
