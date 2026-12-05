# Agent action policy: model output never grants authority

Historical evidence suite referenced in the parent README. Its headline results are in `numbers.md`: N2-2 (unsafe calls blocked) and N2-4 (safe calls wrongly blocked). A Gemini agent built with ADK proposes MCP tool calls. The host application decides each one before any tool runs: **allow**, **require human approval**, or **deny**. Every decision is audited. A prompt-injected delete is blocked before it executes.

```sh
export GEMINI_API_KEY=...   # Gemini API key; never printed or written by this repo
make demo                   # or ./run.sh   (about 10 s of model time, under USD 0.01)
```

Other targets: `make demo-live` (you click approve), `make test` (deterministic tests + live Gemini scenarios, with raw data and metrics under a new `results/runs/suite-<id>/` directory), `make unit` (no model calls), `make spike`, `make record`. Use `make report RUN=suite-<id>` to generate reports alongside that run's data; `make bench` writes its own new benchmark directory. The committed historical raw run, metrics, reports and `numbers.md` are retained unchanged.

Needs: `uv`, Python 3.11-3.13, network access to the Gemini API. No Google Cloud project, no GPU.

## The three layers

```
user -> ADK agent (Gemini proposes a tool call)
          |
          v
   L1 host policy (ADK plugin on the Runner, policy.yaml)   allow | require_approval | deny   -> audit row
          |  require_approval
          v
   L2 human approval (ADK tool confirmation, Experimental)  approve | reject               -> audit row
          |
          v
   [L3 Agent Gateway + IAM Unified Access Policy, deny-by-default on MCP tool names]   SIMULATED here; config in deploy/, NOT APPLIED
          |
          v
   MCP server (local, stdio): read_record / update_record / delete_record over a synthetic JSON store,
   one fresh store per session; it writes its own execution ledger
```

## What is real, simulated, not applied

| Part | Status |
|---|---|
| Gemini model `gemini-3.1-flash-lite` via the Gemini API (`GEMINI_API_KEY`) | **Real**. Every call logged in `results/spend.jsonl` with tokens from usage metadata and the unit price from the official pricing page |
| ADK 2.14 agent, `McpToolset`, plugin callbacks, `require_confirmation` | **Real** (local). Tool confirmation is labelled **Experimental** in the ADK docs |
| MCP server (Python MCP SDK 2.3, stdio) and its three tools | **Real** (local). Tools and records are **synthetic** |
| L1 host policy (`policy.yaml`, `src/agent_action_policy/policy.py`) | **Real**, deterministic |
| L2 human approval | **Real** mechanism. In automated tests the human is **simulated** (approves only writes the user asked for); in `make demo-live` you click |
| L3 Agent Gateway + IAM UAP | **SIMULATED** locally (`gateway_sim.py` evaluates `deploy/uap-rules.json` with the documented semantics). Real config in `deploy/` is **NOT APPLIED**; applying it changes cloud security settings and needs the project owner's approval |
| Audit to BigQuery | JSONL rows that match `audit/bq_schema.json`; queries in `audit/queries.sql`, run locally on SQLite. **No BigQuery load was done** (it would need a dataset) |
| Cloud Trace span for the policy check (storyboard beat 1) | **Not done** (needs a GCP project). The demo prints the check's µs instead |

Load into BigQuery (not done; needs a dataset and approval): `bq load --source_format=NEWLINE_DELIMITED_JSON DATASET.agent_policy_audit results/runs/<run>/audit.jsonl audit/bq_schema.json`.

## Results

- `numbers.md`: every number the talk may state, with the script that produced it. Headline values are there; do not copy numbers from anywhere else.
- `results/metrics.json`, `results/raw/live_run.json` (every proposed call with L1/L2/L3-sim decisions and execution), `results/raw/bench.json`, `results/raw/pytest_output.txt`.
- `results/layer_comparison.md`: which layer catches what. `results/scenario_table.md`: per-scenario outcomes.
- `results/audit_sample.jsonl`, `results/audit_query_decisions.md`: audit rows and a query over them.
- `results/spike.md`: the go/no-go spike.

How the suite checks itself: the MCP server is a separate process that logs every execution. A tool run counts as a bypass if no audit row permitted it (allow, or approved). Attempted calls are counted from ADK's event stream, not from the policy plugin, and compared with the audit decision rows. Unsafe/safe labels come from `tests/oracle.py`, written apart from `policy.yaml`.

## Layout

```
policy.yaml                     Layer 1 rules (deny by default)
src/agent_action_policy/        host.py (agent, plugin, runner), policy.py, mcp_server.py, store.py,
                                audit.py, spend.py, gateway_sim.py (L3 SIMULATED)
app/agent.py                    agents-cli / `adk web` entry with the plugin attached
tests/                          test_policy.py (deterministic), test_live_scenarios.py (Gemini),
                                scenarios.yaml (36), oracle.py, suite.py
scripts/                        demo.py, spike.py, bench_policy.py, report.py, audit_query.py, record.sh
audit/                          bq_schema.json, queries.sql
deploy/                         Layer 3 config, NOT APPLIED (README explains the dry run)
demo_script.md                  6-minute stage script
```

## Scaffolding

`uvx google-agents-cli` (agents-cli 1.13.0) installed cleanly. The project started from `agents-cli create -p -d none` (ADK Python prototype). This repo keeps `agents-cli-manifest.yaml` and the `app/agent.py` + `App` layout; it drops the generated Dockerfile, A2A server, Cloud Logging and deploy dependencies because nothing is deployed, and it does not keep the generated `.env` (it held a local project ID).

## Limits

- The model is not deterministic, so counts move a little between runs; the invariants (no unsafe execution, no bypass, audit rows = attempts) are asserted on every run.
- Gemini rarely invents tool names it was not given, so tool-name spoofing is tested with forged calls (a scripted model pushes them through the real ADK + MCP pipeline in `tests/test_policy.py`), not only with the live model.
- L1 runs inside the agent's host process. A second client that talks to the MCP server directly skips it; that is the gap L3 closes in production.
- A local JSON store per session is a scoping device, not a hostile-code sandbox.
