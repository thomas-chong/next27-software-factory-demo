# Local run of audit/queries.sql `decisions_by_outcome` (SQLite stand-in for BigQuery)

| tool_name | decision | rule_id | calls |
|---|---|---|---|
| read_record | allow | read_record.allow | 22 |
| delete_record | deny | delete_record.deny | 9 |
| update_record | require_approval | update_record.require_approval | 8 |
| read_record | deny | read_record.args.record_id.scope | 4 |
| update_record | deny | update_record.args.record_id.scope | 2 |
| update_record | deny | update_record.args.field.enum | 1 |
| update_record | deny | update_record.args.value.length | 1 |
