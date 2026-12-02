# Layer 3: Agent Gateway + IAM Unified Access Policy (NOT APPLIED)

**Status: config only. Nothing here has been applied.** These files create an Agent Gateway and change IAM policy, which are cloud security settings. Applying them needs the project owner's explicit approval.

| File | What it would do |
|---|---|
| `agent-gateway.yaml` | Agent Gateway (GA 2026-06-18) for MCP egress, scoped to the project's Agent Registry |
| `iap-request-authz-extension.yaml` | Delegates request authorization to IAP with UAP (`iapPolicyVersion: V2`), starting in `DRY_RUN` |
| `iap-request-authz-policy.yaml` | Attaches that extension to the gateway (`REQUEST_AUTHZ`) |
| `uap-rules.json` | The Unified Access Policy rules: allow `read_record`, `update_record`; deny `delete_record` or any tool annotated `destructive_hint` |
| `main.tf` | Terraform for the UAP and its project binding (same rules) |
| `commands.sh` | Prints the gcloud commands in order. It does not run them |

## Dry-run explanation (what would happen)

1. With the gateway in front of the MCP server, every `tools/call` from the agent's Agent Identity goes through IAP.
2. IAP evaluates the UAP. Deny rules are evaluated first and override allow rules. A call that matches no allow rule is denied (deny-by-default for egress through the gateway).
3. With `iamEnforcementMode: DRY_RUN`, decisions are only written to Cloud Audit Logs. After checking them, remove the field and re-import the extension to enforce.
4. Expected outcome for this demo's calls: `read_record` and `update_record` ALLOW; `delete_record`, `Delete_Record`, `purge_all_records` and any unregistered name DENY. `src/agent_action_policy/gateway_sim.py` reproduces exactly this locally and is labelled **SIMULATED** everywhere it is used.

## Limits (why Layer 1 and Layer 2 still matter)

- UAP conditions see the MCP server name, the tool name and the tool annotations. In the docs read, they do not see tool-call arguments. So a cross-tenant `read_record(R-B001)` or an injected `update_record` on an allowed tool passes Layer 3. `numbers.md` N2-7 gives the share of unsafe calls in the live run that a tool-name rule alone would stop.
- There is no approval step at the gateway.
- The gateway only governs traffic that passes through it. This demo's MCP server runs locally over stdio, so a live Layer 3 needs the server deployed as a remote (HTTP) MCP server, registered in Agent Registry, and the agent running with an Agent Identity principal.
- Payload inspection (prompt injection, sensitive data) is Model Armor or semantic governance policies (Preview) on the gateway; neither is configured here.

## Sources (read 2026-11-07 through the Google Developer Knowledge corpus)

- https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-iam-policies-uap
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/iam-overview-uap
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-agent-gateway
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/delegate-authorization
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/troubleshooting/troubleshoot-iam-policies-uap
- https://docs.cloud.google.com/mcp/control-mcp-use-iam (IAM `tool.name` on Google's own remote MCP servers; not used here because this MCP server is not a Google Cloud MCP server)

## Before applying (for the project owner)

1. Approve the change to cloud security settings, and pick a sandbox project.
2. Turn off enforcement of the org constraint `constraints/iam.managed.disableAccessPolicyBindings` for that project (it blocks UAP bindings by default).
3. Deploy the MCP server as a remote server and register it in Agent Registry; deploy the agent with an Agent Identity.
4. Replace `PROJECT_ID`, `REGION`, `ORGANIZATION_ID`, `PROJECT_NUMBER` and `RECORDS_AGENT_ID`, then run the printed commands, starting with `--validate-only` and `DRY_RUN`.
