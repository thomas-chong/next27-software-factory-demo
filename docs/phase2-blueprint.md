# Software factory blueprint: planned for April

The following Google Cloud design is planned, not a deployed service. Today the repository contains a local release-gate mock and an offline rehearsal of all five stages.

## Five-stage flow

Stage presentation below is conditional on cloud verification; replayed portions will be captioned **Pre-run on Google Cloud**, and the local fallback will be captioned **Simulated locally**.

| Stage | Planned flow | Stage presentation |
|---|---|---|
| 1. Receive work | A GitHub issue webhook, received by a Cloud Build webhook trigger, wakes the ADK coordinator on Agent Runtime. Developer Connect links the repository. | Live webhook and coordinator |
| 2. Propose in isolation | The coordinator launches Antigravity CLI in a separate Gemini Enterprise Agent Platform sandbox on a feature branch to propose a fix and open a pull request. The builder receives a restricted model key, not Google Cloud credentials or merge and deploy authority. | Live sandbox builder |
| 3. Check independently | A separate ADK checker writes verification the builder cannot edit and triggers Cloud Build in a clean environment. At most one repair round; unresolved issues go to a person. | Live checker verdict; Cloud Build execution is pre-run and replayed with its caption |
| 4. Review and release | An independent ADK reviewer inspects the diff; a person handles merge and Cloud Deploy approval. Artifact Registry stores the reviewed digest-pinned image for promotion to Cloud Run, protected by Binary Authorization. | Live approval click; Cloud Deploy rollout is pre-run and replayed with its caption |
| 5. Inspect the record | Cloud Trace and Cloud Logging show agent and tool steps, build activity, identity and approval outcomes. | Inspect correlated evidence, captioning any pre-run records |

ADK coordinator, checker and reviewer agents run on Agent Runtime; only the coding agent runs in the isolated shell workspace. Parallel tasks never share a workspace; merge conflicts still go to the human merge step. Hosted coordination with Sessions is intended to continue independently of a laptop, not by keeping the short-lived builder sandbox alive indefinitely. The sandbox is removed after the task; compatibility and task duration still require verification.

## Intended product roles

| Area | Intended role |
|---|---|
| Agent workspace | Google Antigravity (Antigravity CLI) proposes code changes. Swap the coding harness without changing the factory rules. |
| Coordination and checking | Agent Development Kit (ADK) agents coordinate work and perform independent checks, hosted on Agent Runtime (Gemini Enterprise Agent Platform). Sessions provide stateful run coordination. |
| Isolated execution | Gemini Enterprise Agent Platform sandboxes provide task-isolated Linux workspaces for parallel work. |
| Tool and credential boundaries | Agent Gateway governs remote MCP and tool traffic routed through it. Agent Identity, Identity and Access Management (IAM), Secret Manager and sandbox identity separation are intended to keep long-lived credentials and release authority outside the builder. Model Armor is intended to screen applicable coordinator/checker interactions; builder model-key calls require separately verified screening. |
| Source and verification | Developer Connect links the source repository. Cloud Build runs checker verification in an environment the builder cannot modify. |
| Release | Artifact Registry stores the image; enforcing Binary Authorization policy blocks unattested images; Cloud Deploy coordinates human-approved promotion to Cloud Run. |
| Telemetry | Cloud Trace carries OpenTelemetry traces across agent and tool steps; Cloud Logging records build, identity, and approval events. |

See [acceptance criteria](acceptance-criteria.md) for evidence required before presenting these integrations as working. Working ADK and pipeline templates remain planned.
