# Software factory blueprint: planned for April

This document describes the intended broader factory associated with the proposal **“Own a scalable software factory with Antigravity and Agent Platform.”** The repository currently contains only a local release-gate mock. The cloud workflow below is a plan, not a deployed service or a live demonstration. The talk proposal has not been accepted.

## Intended flow

1. **Receive work.** A GitHub issue event starts a coordinator through a Cloud Build webhook trigger.
2. **Propose in isolation.** An Agent Development Kit (ADK) coordinator runs Antigravity CLI in an isolated Gemini Enterprise Agent Platform sandbox on a feature branch. The builder receives a restricted model key, not Google Cloud credentials or merge and deploy authority. The sandbox is short-lived and removed after the task.
3. **Check independently.** A separate ADK checker creates and runs verification that the builder cannot change, using Cloud Build in a clean environment. The plan allows at most one repair round; unresolved issues go to a person.
4. **Review and release under human control.** An independent reviewer inspects the change. A person handles merge and approves promotion through Cloud Deploy. The release uses the reviewed, digest-pinned image, with Binary Authorization protecting Cloud Run deployment.
5. **Inspect the record.** Cloud Trace and Cloud Logging provide visibility into agent steps, tool calls, build activity, identity, and approval outcomes.

The design separates proposing and checking from release authority. The host controls which actions and targets are allowed, while a human remains responsible for merge and release approval. Agent permissions, credentials, and execution are intended to stay bounded to the assigned task; the design does not call for invasive or autonomous offensive activity.

## Intended product roles

| Area | Intended role |
|---|---|
| Agent workspace | Google Antigravity (Antigravity CLI) proposes code changes. The factory rules should not depend on one coding harness. |
| Coordination and checking | ADK agents coordinate work and perform independent checks, hosted on Agent Runtime (Gemini Enterprise Agent Platform). Sessions provide stateful run coordination. |
| Isolated execution | Gemini Enterprise Agent Platform sandboxes provide task-isolated Linux workspaces for parallel work. |
| Tool and credential boundaries | Agent Gateway, Agent Identity with Identity and Access Management (IAM), and Secret Manager are intended to limit tool access and keep long-lived credentials outside the builder sandbox. Model Armor is intended to screen applicable model interactions; the builder's own model-key calls require their own screening. |
| Source and verification | Developer Connect links the source repository. Cloud Build runs checker verification in an environment the builder cannot modify. |
| Release | Artifact Registry stores the image; Binary Authorization enforces image requirements; Cloud Deploy coordinates human-approved promotion to Cloud Run. |
| Telemetry | Cloud Trace carries traces across agent and tool steps; Cloud Logging records build, identity, and approval events. |

These are planned roles, not claims that the services are configured, connected, or enforced in this repository. No deployment or permissions are provided by this document.
