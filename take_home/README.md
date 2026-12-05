# Software factory take-home templates

**Status: not yet run on Google Cloud.** These bounded examples complement the [five-stage blueprint](../docs/phase2-blueprint.md) and [harness-versus-guardrail checklist](../docs/harness-versus-guardrail.md). They are not a provisioned factory, a production security boundary or evidence of an approved release.

## Who owns what?

The following describes intended cloud responsibilities. The local `agents.py` is a tool-free ADK workflow for a fixed sample candidate: a sequential coordinator initializes the sample, the checker validates it, and the reviewer issues a recommendation while holding release. It does not invoke a coding CLI, model, arbitrary task, or repair loop. The YAML files describe the separate build and delivery template path, not an automatic connection to the agent workflow.

- ADK coordinator: accepts scoped work, coordinates the builder and independent checks, allows at most one repair and escalates unresolved failures. Hosted Agent Runtime with Sessions is the intended source of coordination state; it is not a persistent builder workspace.
- Coding harness: Antigravity CLI (or another CLI) proposes a benign change in a separate short-lived workspace. It does not own test policy, verdicts, merge, approval or deployment. Separate workspaces do not prevent merge conflicts.
- ADK checker: independently specifies verification and evaluates results. The trusted checker source, executor and evidence must live outside the candidate's authority. A candidate-authored passing report is not independent evidence.
- ADK reviewer: evaluates the proposed change and reports an advisory decision. The human retains merge authority and Cloud Deploy approval; a model cannot grant either.
- Pipeline templates: Cloud Build, Cloud Deploy and Skaffold describe the build/render/promotion path. The intended promotion uses one reviewed immutable image digest; the release approval and enforcing Binary Authorization policy remain separate controls.

## Offline checks and their limits

From the repository root, `make -C take_home verify` runs fake-based role tests, strict YAML parsing and duplicate-key/structure/lint checks, plus the local banner handler test. It needs the optional [YAML parser](requirements-verify.txt) already installed; the core `make verify` remains standard-library compatible. No provider schema validator, Skaffold render, container build or `gcloud` command is run.

With the pinned [ADK](requirements-agent.txt) already installed in a local Python environment, use `make -C take_home sdk-smoke PYTHON=/path/to/environment/bin/python`. This runs the real ADK in-memory coordinator with a clean credential environment and an explicit network guard. ADK 2.14.0 passed the local smoke: checker accepted the inert sample, reviewer recommended human review, and release held. The agent-template API is available in this version; graph workflows are the newer ADK design option. These tests cannot establish model behavior, provider API acceptance, isolation, IAM, deployment, attestation or human approval.

## Cloud prerequisites (planned, not provisioned)

A real run needs an authorized billing-enabled demo project, supported region for the selected Agent Runtime, sandbox and delivery services, enabled corresponding APIs, and a scoped source connection and authenticated webhook. It also needs separately provisioned identities and permissions for coordination, isolated builder model access, independent verification/build, artifact publishing, release creation, human approval and Cloud Run execution. Keep long-lived source credentials and Google Cloud credentials outside the builder. The builder must not edit trusted checker or build configuration. Target names, service accounts, registry, image and region need verified environment-specific values before use.

Plan for Agent Runtime/Sessions, Developer Connect, Cloud Build, Artifact Registry, Cloud Deploy, Cloud Run, IAM, Secret Manager, Binary Authorization, Logging and Trace, with explicit applicable Model Armor screening and Agent Gateway tool routing. Record digest-bound review, build, attestation and approval evidence independently; verify an unattested image is actually rejected under an enforcing policy. No coverage is assumed for direct builder model traffic. Check regional availability, quotas, pricing and cleanup before provisioning. Expected cost is not yet estimated from a verified configuration; actual spend is unknown. The [acceptance criteria](../docs/acceptance-criteria.md) define what must be captured before describing this as a working cloud pipeline.

## Antigravity headless feasibility and TTL

Local evidence: Antigravity CLI 1.5.24 starts in a throwaway ARM Ubuntu container with networking disabled and no Google Cloud credentials or model key forwarded. The unauthenticated headless invocation exits with code 1 after 0.272 seconds; no model call or software fix occurred. Ownership/restrictions of any host-side key were not verified. This is a startup/authentication observation, **not a successful headless coding run**. The [sanitized local result](headless-local-result.json) records the measured failure. Official [API-key authentication documentation](https://antigravity.google/docs/install) supports the Gemini provider with a Gemini API key for headless use, but does not establish that the available key is authorized or that the same path works in the selected managed shell sandbox. Authenticated headless execution remains blocked pending an approved restricted credential and a verified private environment.

The existing local plan's sandbox TTL cap is 300 seconds, a demo constraint rather than a documented provider limit. No useful fix-duration measurement exists. Do not size TTL from the failed startup. When authorized, measure provisioning, authenticated completion of a small benign fix and teardown separately, record timings including retries, and check the provider's supported bounds before adjusting the cap. Hosted coordination with Sessions is separate from sandbox TTL. Until proven, the local simulated release-gate demo remains the fallback, not a claim of a working alternative hosted coding CLI.

## Public product references

- [ADK Agent Runtime deployment](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent) and [ADK session management](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions/manage-with-adk): session expiry is separate from execution workspace lifetime.
- [Using Skaffold with Cloud Deploy](https://docs.cloud.google.com/deploy/docs/using-skaffold), [manifest management](https://docs.cloud.google.com/deploy/docs/using-skaffold/managing-manifests) and [promotion approval](https://docs.cloud.google.com/deploy/docs/promote-release): rendered artifacts and target approval are documented features, not evidence this composition works.
- [Antigravity headless CLI](https://antigravity.google/docs/cli/headless) and [sandbox overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox): neither establishes a successful authenticated CLI run in this configuration; the consulted documentation did not establish a shell sandbox TTL limit.
