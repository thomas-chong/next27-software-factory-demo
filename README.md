# Own a scalable software factory with Antigravity and Agent Platform

Coding agents on developers’ laptops become hard to coordinate and control at team scale. Give each builder an isolated workspace and scoped identity, let an independent checker verify its changes, and keep digest-pinned releases under human control.

**Google Cloud products:** Google Antigravity, Gemini Enterprise Agent Platform (Agent Runtime and sandboxes), Agent Development Kit (ADK), Developer Connect, Cloud Build, Artifact Registry, Binary Authorization, Cloud Deploy, Cloud Run, Identity and Access Management (IAM), Secret Manager, Model Armor, Cloud Trace and Cloud Logging.

![Five planned stages: receive a GitHub issue through Cloud Build and Developer Connect; an ADK coordinator on Agent Runtime launches Antigravity CLI in a separate sandbox; an independent ADK checker uses Cloud Build with tests the builder cannot edit; an independent ADK reviewer and human approve a digest-pinned release using Artifact Registry, Binary Authorization, Cloud Deploy and Cloud Run; Cloud Trace and Cloud Logging record the outcome. All five stages are simulated locally.](docs/images/factory-flow.svg)

**Status:** local mock today for release-gate decisions, plus an offline rehearsal of all five stages with simulated Google Cloud calls. The [component evidence](take_home/numbers.md) includes benign Model Armor screening, a standalone Gemini Agent Platform request, and explicit clean verdicts before and after a real fixed-text model request. No full factory is deployed or cloud pipeline verified; the hosted integration is planned for April. *Proposed talk for Google Cloud Next ’27 (not yet accepted).*

## Start here: `make demo`

With Python 3.10+ and `make`, run:

```bash
make demo
```

At the prompt, type `approve fixture-001` for one mock release, or press Enter to leave it held. Approval is simulated. In the planned design, ADK agents run on Agent Runtime and the coding agent runs in an isolated sandbox. Parallel tasks never share a workspace; merge conflicts still go to the human merge step.

![Captured local output: preview allowed for the approved target, denied for another target, and release held until the simulated reviewer approves.](docs/images/demo-transcript.svg)

Selected fields from the local demo; the digest is omitted.

Run `make verify` to check the offline components together.

## Other components

| Component | Purpose |
|---|---|
| [Release control](docs/release-control.md) | Walk through the gate and replay it over local HTTP. |
| `python3 -B blueprint_rehearsal.py` | Follow a sample change through five stages, a simulated checker and reviewer, and at most one retry before a human steps in. |
| [Cloud adapters](cloud_e2e/provider-contract.md) | `make -C cloud_e2e cloud-e2e`: offline tests with stubbed Google Cloud calls; live execution remains unavailable. |
| [Historical evidence policy suite](evidence-policy-suite/) | Earlier ADK + Gemini host-policy experiment with real model calls; precursor of the factory’s release gate, not this talk’s demo or numbers. |

## Take home

- [Five-stage blueprint](docs/phase2-blueprint.md), [harness-versus-guardrail checklist](docs/harness-versus-guardrail.md) and [cloud acceptance criteria](docs/acceptance-criteria.md).
- [Take-home ADK role examples and Cloud Build/Cloud Deploy/Skaffold templates](take_home/README.md): locally tested for the fixed sample and YAML structure; **not yet run on Google Cloud**. Use `make -C take_home verify` with the optional YAML parser to recheck them. The live integration is planned for April; the local demo remains the stage fallback.

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE).
