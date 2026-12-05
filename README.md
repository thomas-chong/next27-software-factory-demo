# Own a scalable software factory with Antigravity and Agent Platform

Let a sandboxed coding agent propose changes, then build once and keep release approval and audit outside the agent.

*Proposed talk for Google Cloud Next '27 (not yet accepted).*

![Six stages: plan and propose, review source, build once, gate and preview, release, and audit. The sandbox sends a patch; the build sends an image digest. A separate reviewer approves the digest and target before release. The gate sends its decisions to audit, even when no release happens. The local demo simulates the last three stages.](docs/images/factory-flow.svg)

The talk uses **Antigravity CLI (Google Antigravity)** as an agent workspace example. Swap in any agent harness; the factory owns the build, approval, and audit rules. See the [Google Cloud reference design](docs/release-control.md#google-cloud-reference-design).

## What the demo shows

![Captured output: the gate allows the approved preview target, denies the other target, and holds release. After the synthetic reviewer types approve fixture-001, the gate allows one mock release write.](docs/images/demo-transcript.svg)

Captured from the local demo. The image shows selected fields and omits the digest.

## Run it locally

With Python 3.10+ and `make`:

```bash
make demo
make test
python3 -B verify_claims.py
```

At the demo prompt, type `approve fixture-001` to allow one mock release, or press Enter to leave it held.

## What this is / is not

- **Local release-gate rehearsal.** Standard-library Python; no cloud calls, agent calls, repository changes, or real releases.
- **Simulated approval.** The gate checks the exact candidate digest and target; the fixture does not authenticate the reviewer or demonstrate production safety.
- **This repository is a local mock today.** It demonstrates only release-gate decisions and in-memory mock writes; it does not run coding agents, verify a change in Cloud Build, deploy to Google Cloud, or release software.
- **The broader factory is planned for April.** The intended Google Cloud design covers an isolated Antigravity CLI workspace, independent checker and reviewer steps, human-controlled release approval, and audit telemetry. It is a plan, not a live or accepted cloud implementation. See the [conceptual blueprint](docs/phase2-blueprint.md).
- **No accepted-talk claim.** The proposal is not yet accepted; products and workflows in the blueprint are intended design, not demonstrated capabilities.

[Read the release-gate walkthrough and HTTP replay instructions](docs/release-control.md).

For a broader **offline model of the five-stage blueprint**, run `python3 -B blueprint_rehearsal.py`. It uses a deterministic text fixture, separate local checker and review functions, bounded repair, and synthetic approval. It invokes no agent harness, actual repository, cloud service or real release. The original `make demo` remains the stage fallback. The [live acceptance checklist](docs/overnight-acceptance.md) marks every cloud integration as unverified.

The [cloud adapter package](cloud_e2e/provider-contract.md) adds a single offline command: `make -C cloud_e2e cloud-e2e`. It exercises fake-provider orchestration, Model Armor verdict parsing, bounded sandbox lifecycle requests, build digest and rollout evidence checks, and a prepared-metadata recording plan. `--live` fails closed because the authenticated provider is not wired or verified; no cloud resource is created.

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE).
