# Overnight acceptance: software factory

**Own a scalable software factory with Antigravity and Agent Platform** — Form A, field 11. Acceptance contract, 5 December 2026.

**Status: local authoring only; no actual workload service called tonight in this documentation pass.** Authentication unavailable. Documentation lookup is not cloud execution. Nothing here proves a live integration, deployed application, or policy enforcement. The existing local release-gate mock remains the offline fallback; refer to [release control](release-control.md) and the [planned blueprint](phase2-blueprint.md). The demo target is an authorized, benign software change in a dedicated repository or isolated demo branch, never an external system or a security exploitation task.

## Product-to-evidence matrix

The evidence column is a requirement, not a claim. All cloud rows remain **planned / unverified** until authentic, redacted evidence exists.

| Form stage | Product and documented role | Evidence required for acceptance | Current gap |
|---|---|---|---|
| 1. Receive work | GitHub issue webhook, [Cloud Build webhook triggers](https://docs.cloud.google.com/build/docs/automate-builds-webhook-events), Developer Connect source linkage ([audit records](https://docs.cloud.google.com/developer-connect/docs/audit-logging)), [ADK on Agent Runtime](https://adk.dev/deploy/agent-runtime/agents-cli/) | One authorized issue event correlated to one build and one hosted coordinator session; source link and source revision recorded; duplicate and unauthorized event rejected | No verified event delivery, repository link, trigger, or hosted agent |
| 2. Propose in isolation | [Antigravity CLI](https://antigravity.google/docs/cli/headless), Gemini Enterprise Agent Platform [sandboxes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox), Agent Identity, IAM, Secret Manager | CLI version, sandbox lifecycle evidence, scope of permitted actions, proposed diff/PR identifier, and isolation review; no credentials or sensitive payloads captured | No verified CLI-in-shell-sandbox compatibility, isolation configuration, model access or PR |
| 3. Check independently | ADK checker and Cloud Build ([audit logging](https://docs.cloud.google.com/build/docs/securing-builds/audit-logs)) | Protected checker source revision and checksum; independent test result bound to candidate revision; bounded repair count; failure remains blocked | No hosted checker, protected execution boundary or real build results |
| 4. Review and promote | ADK reviewer, Artifact Registry, Binary Authorization ([attestations and enforcement](https://docs.cloud.google.com/binary-authorization/docs/overview)), [Cloud Deploy approval](https://docs.cloud.google.com/deploy/docs/promote-release), Cloud Run | Review outcome, independently built image digest, attestation record, actual human decision on the same candidate, rollout state and matching running revision digest | No real review, attestation, approval, rollout or running revision; policy enforcement separately pending |
| 5. Inspect record | Cloud Trace and Cloud Logging; [ADK runtime observability](https://adk.dev/deploy/agent-runtime/agents-cli/), Cloud Build and Developer Connect audit records | Correlated agent/tool spans and build, identity and approval records; sanitized exports with timestamps and stable run aliases | No live spans or logs; audit record availability must be verified rather than assumed |

The product documentation confirms general capabilities, not this particular composition. The Antigravity headless guide does not establish compatibility with a custom managed shell sandbox or restricted-key authentication. Cloud Build webhook triggers support external HTTP events; Developer Connect source linkage alone does not establish issue-event delivery. Data Access audit logs may require separate enablement, and the Cloud Build audit documentation identifies webhook receive methods that do not generate audit logs. Correlation therefore needs explicit non-sensitive event records as well as audit metadata.

## Acceptance boundaries

- **Webhook:** authenticated source and dedicated demo repository only; validate event type, scope and delivery identity before accepting work. Ignore duplicate deliveries and unsupported events. Secret Manager is the intended secret boundary, not a claim that any secret exists. No raw webhook body or secret-bearing URL in evidence. Any missing authentication or unexpected source is a stop condition.
- **Sandbox:** Agent Runtime coordinates; the shell workspace is a separate short-lived execution boundary. Google documents that sandbox code does not inherit parent Agent Identity or ambient project credentials. Acceptance also requires independent confirmation that this particular configuration preserves that separation, limits network access and workspace scope, and cleans up after the task. No merge, approval, deployment, infrastructure administration or checker modification authority belongs to the builder. Unexpected access or inability to verify isolation blocks acceptance.
- **Restricted model access:** the proposal calls for a narrowly restricted model key, not general Google Cloud credentials. This is not an implemented credential design. Key compatibility, scope and lifetime remain unverified; no key values, handling procedures or secrets belong in the repository or evidence. [Model Armor logging documentation](https://docs.cloud.google.com/model-armor/configure-logging) distinguishes audit metadata from full-payload sanitize logging. Direct model-key requests made by the builder must not be described as covered by project floor settings. Evidence of directly applied screening on applicable inputs and outputs, and verified coverage of actual model interactions, is missing. An isolated template check would not by itself prove that all builder traffic is screened. Unknown coverage must stay explicitly labelled a gap.
- **Protected checker:** the builder's proposed code is not the source of truth for test definitions, verdicts or release decisions. Require independent control of checker source, execution configuration and results; record both checker and candidate revisions. A builder-authored success message cannot count as a test result. At most one repair round is permitted in the proposal; remaining failure or ambiguous evidence requires human escalation. Local mock success alone does not establish this protection. Do not perform vulnerability reproduction or offensive testing as part of this demo.
- **Human release authority:** independent reviewer output is advisory. A real person owns merge and promotion decisions; neither coordinator nor reviewer may approve on that person's behalf. Cloud Deploy supports programmatic approvers as well as users, so a pending-approval screenshot alone does not prove human separation. Require independently verified actor separation and digest-bound approval, including evidence that missing or rejected approval cannot authorize the candidate. An automated simulation must be captioned simulated, never human-approved. [Cloud Build attestation guidance](https://docs.cloud.google.com/build/docs/securing-builds/secure-deployments-to-run-gke) distinguishes image attestations from deployment policy enforcement; an attestation alone also does not prove checker success or human approval.

## Pending reviewer controls

Do not mark any of the following as enabled, tested, enforced or approved. They require reviewer clearance and separate evidence; no project change is proposed by this document.

| Control | Required distinction |
|---|---|
| Binary Authorization project policy | Attestation evidence is not policy enforcement. Default allow-all, if retained, is not a blocking policy. No actual attestation observed tonight. |
| Agent Gateway | Planned tool-access governance; no verified registration or enforcement. |
| Model Armor floor settings | Pending project-wide configuration; does not establish coverage of builder model-key requests. Direct template screening is also unverified. |
| Secure Web Proxy | Pending network governance; sandbox isolation is not proof that this proxy is active. |

## Evidence manifest contract

Future evidence must be reviewable offline. This is a schema outline, not a populated run or a new evidence file. Record each entry only from actual source material, distinguishing `local_mock`, `live_verified`, `planned`, `blocked`, and `pending_reviewer`. Unknown values are absent or explicitly unknown, never invented. Each entry should include:

- Run alias, mode, stage number, UTC start/end, status, candidate revision, and product name/version where known.
- Artifact path, capture/source type, checksum of the redacted export, claim supported and limitation; consistent pseudonymous event/build/session/trace/release aliases across exports.
- Checker revision and result, repair count, reviewer decision, human approval state/actor class, image digest and attestation state where relevant. Keep content hashes intact; mask infrastructure paths separately.
- Rejection/block reason, outstanding controls, resource cleanup status and verified cost ledger with resource, start/end and estimated versus observed cost. No actual resource inventory, cost measurement or cleanup proof is available from this authoring pass.

An offline verification of the manifest should check referenced files and checksums, candidate/digest consistency, stage ordering, distinction between mock and live records, and missing evidence. It cannot establish cloud state from fabricated or unsigned fixture data. Documentation citations support capability claims only. A live end-to-end claim remains blocked unless all five stage records are authentic and correlated and outstanding enforcement limitations are clearly disclosed.

## Recording checklist (future, not recorded)

- [ ] 3–5 minute recording begins with the submitted title and explicitly identifies run mode (local mock or actual live run).
- [ ] Stage 1: show sanitized issue/event and correlated trigger/session evidence.
- [ ] Stage 2: show proposed benign diff, sandbox lifecycle and verified boundary evidence, not credentials or terminal authentication output.
- [ ] Stage 3: show checker result and protected source identity; label bounded repair and escalation outcomes truthfully.
- [ ] Stage 4: show reviewer outcome, digest-bound release evidence and actual human actor's decision if available. Caption missing approval, attestation or enforcement separately.
- [ ] Stage 5: show correlated trace and logging records and any cleanup evidence; disclose pending controls and missing telemetry.
- [ ] Check every frame and audio for private project names/numbers, account emails, tokens, secret URLs, hosts, IPs, personal data and internal guide text; use consistent placeholders. Never include raw prompts/responses or credential-bearing screens.
- [ ] Preview/poster under 10 MB; captions and evidence manifest agree with README's current versus planned claims. No upload, publication or release has occurred in this pass.

Sources above were located using Google Developer Knowledge on 5 December 2026. They describe documented capabilities; no authenticated project access was available for verification.
