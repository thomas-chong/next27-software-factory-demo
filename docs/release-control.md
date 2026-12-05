# Release control: reference design and fixture

## Google Cloud reference design

The proposed talk starts with the whole software factory, then follows one change through increasingly strict controls. Antigravity CLI (Google Antigravity) is an example agent workspace. An Agent Development Kit (ADK) worker or any other harness can propose changes without owning the release rules.

| Stage | What breaks | Smallest useful control |
|---|---|---|
| Solo | An agent inherits the developer's workspace and credentials. | Give the worker a narrow tool set in an isolated sandbox. Keep release credentials outside it. |
| Team | Parallel edits collide, and what teammates preview drifts from what was tested. | Review the source, build once with Cloud Build, store the image in Artifact Registry, and preview the exact digest on authenticated Cloud Run. |
| Enterprise | A preview identity gains release authority, and approvals become unauditable. | Use separate IAM identities and narrowly scoped secrets in Secret Manager. Check the action and target at the host. Bind human approval to the reviewed build and target, and record the outcome and reason in the audit trail. |

Separate workspaces and branches isolate edits, but do not prevent ordinary merge conflicts. These are conceptual design components, not services the local fixture calls. The repo currently provides only the local release-gate mock described below. The broader Google Cloud factory, including a digest-pinned preview and separately controlled release authority, is planned for April; it is not deployed or demonstrated here. See the [conceptual blueprint](phase2-blueprint.md).

## Release-gate fixture

Run `make demo`. At the pause, type `approve fixture-001` for one **mock** release, or press Enter to leave it held. Use `make test` to verify the fixture. It uses Python 3.10+ and no third-party dependencies.

| Beat | Gate result | Mock writes (total) | Mock release writes |
|---|---|---:|---:|
| `preview` → `fixture-preview` | Allow | 1 | 0 |
| Same `preview` action → `different-preview` | Deny | 1 | 0 |
| `release` → `fixture-release`, without review | Hold | 1 | 0 |
| Reviewer approves separately; retry the same release proposal | Allow | 2 | 1 |

The proposal carries an action, target, and candidate digest, but no approval. The separate synthetic review binds the exact candidate digest and release target. The gate decides before the in-memory ledger changes. Each gate event reports the decision, reason, and write counts. The fixture does not authenticate a reviewer, generate code, call an agent or tools, access a repository, or perform a release.

The [README terminal image](images/demo-transcript.svg) is a formatted terminal capture of the fixture's CLI. It retains selected fields from the four gate events and the reviewer input; the candidate digest and unrelated terminal metadata are omitted. The numbered [factory diagram](images/factory-flow.svg) is original artwork made from labeled boxes and arrows.

## Read-only HTTP replay

Run `make serve`, then send `GET /rehearsal` to the local server on loopback port `8080`. The endpoint replays the entire fixed fixture, including a scripted synthetic approval. It accepts no proposal or review inputs, stores no state across requests, and never writes to a real release target. Use the CLI for the live reviewer pause.

The provided `Dockerfile` starts the same server on `0.0.0.0`, reading `PORT` (default `8080`), per the [Cloud Run container runtime contract](https://docs.cloud.google.com/run/docs/container-contract). Cloud Run requires a `linux/amd64` image. If approved later, use a private Cloud Run service for replay. This repo does not deploy the service or build or pull an image during rehearsal.

## Historical policy suite

The separate [evidence policy suite](../evidence-policy-suite/) uses Gemini and ADK and is not part of this fixture. Its N2-4 result means host policy denied none of the 18 oracle-safe calls in the benign and approval scenarios. A simulated reviewer separately rejected a requested write by design, so this does not mean every safe action was executed. The denominator excludes safe calls in other scenario categories. See [the historical evidence ledger](../evidence-policy-suite/numbers.md) and `python3 -B verify_claims.py`. The oracle shares the policy's threat model; the suite does not measure that model's completeness, delivery speed, deployment safety, Google Cloud enforcement, or this fixture.
