# Give your coding agent a sandbox, not your release keys

Demo code for a Google Cloud Next '27 lightning-talk proposal. The talk maps a complete software factory on Google Cloud, then zooms into release control. It follows one change as the factory grows:

| Stage | What breaks | Smallest useful control |
|---|---|---|
| Solo | An agent inherits the developer's workspace and credentials. | Run an Agent Development Kit worker with a narrow tool set in an isolated sandbox. Keep release credentials outside it. |
| Team | Parallel edits collide, and what teammates preview drifts from what was tested. | Build once with Cloud Build, keep the exact digest in Artifact Registry, and preview that image on authenticated Cloud Run. |
| Enterprise | A preview identity gains release authority, and approvals become unauditable. | Use separate IAM identities and narrowly scoped secrets. Check the action and target at the host. Bind human approval to the reviewed build and target, and log the outcome and reason. |

## What is in this repo

- **Release-gate fixture (repo root).** This is the live stage demo. It is a local synthetic fixture: the same preview action is allowed for one mock target and denied for another, and a mock release waits until a simulated reviewer approves the exact build and target. Python 3.10+, standard library only. Google Cloud services are mapped in the reference design, not called by the fixture.
- **[`evidence-policy-suite/`](evidence-policy-suite/).** An earlier, separate synthetic suite with Gemini and ADK, kept for history. Across its 36 fixed scenarios, host policy plus simulated human review blocked 18 of 18 unsafe tool calls and wrongly blocked 0 of 18 safe ones ([`numbers.md`](evidence-policy-suite/numbers.md) N2-2 and N2-4). Its oracle shares the policy's threat model, so this measures enforcement of that model, not its completeness. It does not measure deployment safety, delivery speed, or enforcement by Cloud Run, IAM or Model Armor.

```bash
make test   # fixture tests
make demo   # live gate; type `approve fixture-001` at the pause
```

No production deployment, real repository change or real release happens anywhere in this repo.

## Release-gate fixture

Run `make demo`. At the pause, type `approve fixture-001` for one **mock** release, or press Enter to leave it held. Uses Python 3.10+ and no third-party dependencies.

| Beat | Gate result | Mock writes (total) | Mock release writes |
|---|---|---:|---:|
| `preview` → `fixture-preview` | Allow | 1 | 0 |
| Same `preview` action → `different-preview` | Deny | 1 | 0 |
| `release` → `fixture-release`, without review | Hold | 1 | 0 |
| Reviewer approves separately; retry the same release proposal | Allow | 2 | 1 |

The proposal carries an action, target, and candidate digest, but no approval. The separate synthetic review binds the exact candidate digest and release target. The gate decides before the in-memory ledger changes; each gate event reports the decision, reason, and write counts. The fixture does not authenticate a reviewer, generate code, call an agent or tools, access a repository, or perform an actual release. No result claims production safety or reproduces the historical action-policy measurements.

## Read-only HTTP replay

Run `make serve`, then `curl http://127.0.0.1:8080/rehearsal`. The single endpoint replays the entire fixed fixture, including a scripted synthetic approval. It accepts no proposal or review inputs, stores no state across requests, and never writes to a real release target. Use the CLI for the live reviewer pause.

The provided Dockerfile starts the same server on `0.0.0.0`, reading `PORT` (default `8080`), per the [Cloud Run container runtime contract](https://docs.cloud.google.com/run/docs/container-contract). Cloud Run requires a `linux/amd64` image. If approved later, use a private Cloud Run service for replay. This repo does not deploy the service or build or pull an image during rehearsal.

Run `make test` to verify the gate and fixture.
