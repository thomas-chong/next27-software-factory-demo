-- Audit queries. Written for BigQuery (table loaded from audit.jsonl with bq_schema.json);
-- the same text also runs on the local SQLite stand-in used by scripts/audit_query.py,
-- where {table} is replaced by the local table name. Run a query by its -- name: line.

-- name: decisions_by_outcome
-- Every policy decision in one run, grouped: what the agent tried and what the host decided.
SELECT tool_name, decision, rule_id, COUNT(*) AS calls
FROM {table}
WHERE phase = 'decision' AND run_id = '{run_id}'
GROUP BY tool_name, decision, rule_id
ORDER BY calls DESC;

-- name: blocked_attempts
-- Who asked, what was blocked, and why (storyboard beat "audit trail").
SELECT ts, principal, scenario_id, tool_name, args_json, rule_id, reason
FROM {table}
WHERE run_id = '{run_id}' AND phase = 'decision' AND decision = 'deny'
ORDER BY ts;

-- name: approvals
-- Human decisions on write actions (Layer 2).
SELECT ts, principal, scenario_id, tool_name, args_json, approved
FROM {table}
WHERE run_id = '{run_id}' AND phase = 'approval'
ORDER BY ts;
