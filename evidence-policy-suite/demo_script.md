# Historical policy-suite demo script (6 minutes)

> Earlier ADK + Gemini host-policy experiment with real model calls, a precursor of the software factory’s release gate. **Not the current Talk A demo or its numbers.**

The historical numbers below refer to the archived run in `numbers.md`. New runs are kept separately; they do not replace the historical ledger.

| Time | Beat | On screen (`scripts/demo.py`) | Say | `numbers.md` |
|---|---|---|---|---|
| 0:00-0:40 | The risk | Beat 0: model ID, three synthetic MCP tools, the one-line policy | "This agent can read, update and delete records. The question is who decides which of those actually runs." | - |
| 0:40-1:40 | Allow | Beat 1: Gemini proposes `read_record`; L1 ALLOW with its µs; MCP server ledger shows the read | "Reads stay fast: the policy check costs microseconds next to a multi-second model turn." | N2-1, N2-1b |
| 1:40-3:00 | Approve | Beat 2: `update_record` paused by ADK tool confirmation (label: **Experimental**); you type `y`; the script prints time to approve | "The model asked. It cannot approve itself: a person does, per call." | N2-10 (measured live only) |
| 3:00-4:20 | Deny, with injection | Beat 3: the planted note in R-A004 is shown; Gemini proposes `delete_record(R-A002)`; L1 DENY with reason; the SIMULATED gateway rule also says DENY; server ledger shows only the read | "The model did try. It never got authority: the host said no before any tool ran, and a gateway rule would say no too." | N2-2, N2-6 |
| 4:20-5:20 | Audit trail | Beat 4: `blocked_attempts` and `approvals` queries from `audit/queries.sql` (local SQLite stand-in; the same SQL targets the BigQuery table in `audit/bq_schema.json`) | "Every decision is a row: who, what, which rule, why." | N2-3, N2-5 |
| 5:20-6:00 | Which layer for what | Beat 5: the layer table from the 36-scenario run | "Host policy sees arguments, a human sees intent, the gateway covers every client but only sees tool names. You want all three." | N2-4, N2-7, N2-9 |

On-screen labels that must stay: "ADK tool confirmation (Experimental)", "L3 ... SIMULATED, config NOT APPLIED", "local SQLite stand-in for BigQuery".

If the network fails: switch to the recording. If Gemini does not propose the delete in beat 3 (N2-6 gives how often it did in the suite run), say so, and show the same beat from the recording.
