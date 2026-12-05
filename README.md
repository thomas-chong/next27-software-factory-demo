# Build a safe software factory for coding agents on Google Cloud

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
```

At the demo prompt, type `approve fixture-001` to allow one mock release, or press Enter to leave it held.

## What this is / is not

- **Local release-gate rehearsal.** Standard-library Python; no cloud calls, agent calls, repository changes, or real releases.
- **Simulated approval.** The gate checks the exact candidate digest and target; the fixture does not authenticate the reviewer or demonstrate production safety.
- **Google Cloud is the reference design.** A digest-pinned Cloud Run preview with separate IAM release authority is **planned**; this demo does not exercise it.
- **Separate historical evidence.** The [earlier synthetic policy suite and its results](evidence-policy-suite/numbers.md) do not measure this fixture or cloud enforcement.

[Read the release-gate walkthrough and HTTP replay instructions](docs/release-control.md).

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE).
