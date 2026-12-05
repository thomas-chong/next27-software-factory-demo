# Harness versus guardrail checklist

Swap the coding CLI without transferring authority to it. Use this checklist when moving from a single developer to a team or enterprise factory. These are design requirements for the planned Google Cloud implementation, not verified cloud controls.

| Scale | Harness handles | Independent guardrail owns | Check before proceeding |
|---|---|---|---|
| Solo | Read assigned task, edit and propose in its own sandbox | Workspace scope, restricted model access and credential separation | [ ] Builder cannot change the checker or release policy. [ ] Release credentials stay outside the workspace. |
| Team | Work on a dedicated feature branch; respond to at most one repair request | Independent checker, protected tests and Cloud Build; human merge | [ ] Checker source and candidate revision are independently recorded. [ ] Failed verification remains blocked. [ ] Merge conflicts go to a human. |
| Team | Produce a patch, not a release command | Artifact Registry and preview of the exact build digest | [ ] Preview and release use the reviewed digest; different target or image is rejected. |
| Enterprise | Propose changes without approving or deploying them | Scoped IAM identities, Secret Manager, human Cloud Deploy approval and enforcing Binary Authorization policy | [ ] Builder lacks merge and deploy authority. [ ] Missing approval holds release. [ ] Unattested image is rejected. |
| Enterprise | Report task progress | Independent telemetry, applicable model screening and tool-egress controls | [ ] Trace and logs correlate the candidate, verdict and approval. [ ] Actual Model Armor coverage and Agent Gateway routing are verified; gaps disclosed. |

The local mock illustrates digest- and target-bound release decisions; it does not establish production identity or policy enforcement. Use the [take-home templates](../take_home/README.md) (not yet run on Google Cloud) to rehearse roles and pipeline structure locally. Local tests do not check deployed IAM, sandbox isolation, or service enforcement. See the [cloud acceptance criteria](acceptance-criteria.md) for evidence requirements and the [blueprint](phase2-blueprint.md) for product ownership.
