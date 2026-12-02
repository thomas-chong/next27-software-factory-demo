#!/usr/bin/env bash
# NOT APPLIED. This script only PRINTS the gcloud commands for Layer 3. It never runs them.
# Applying them creates an Agent Gateway and changes IAM policy (cloud security settings),
# which needs the project owner's explicit approval first. See deploy/README.md.
set -euo pipefail
cat <<'CMDS'
# 0. Prerequisites (see README): org constraint iam.managed.disableAccessPolicyBindings enforcement OFF,
#    APIs enabled, MCP server deployed as a remote (HTTP) server and registered in Agent Registry,
#    agent running with an Agent Identity principal.
gcloud services enable agentregistry.googleapis.com aiplatform.googleapis.com iam.googleapis.com networkservices.googleapis.com --project=PROJECT_ID

# 1. Gateway (egress, MCP)
gcloud beta network-services agent-gateways import records-agent-gateway --source=deploy/agent-gateway.yaml --location=REGION --project=PROJECT_ID

# 2. IAP authorization extension (DRY_RUN first) and the policy that attaches it to the gateway
gcloud service-extensions authz-extensions import records-iap-authz-ext --source=deploy/iap-request-authz-extension.yaml --location=REGION --project=PROJECT_ID
gcloud network-security authz-policies import records-iap-authz-policy --source=deploy/iap-request-authz-policy.yaml --location=REGION --project=PROJECT_ID

# 3. Unified Access Policy: allow read_record/update_record, deny delete_record or any destructive tool.
#    --validate-only first (server-side check, creates nothing), then without it.
gcloud iam access-policies create records-agent-tools --details-rules=deploy/uap-rules.json --project=PROJECT_ID --location=global --validate-only
gcloud iam access-policies create records-agent-tools --details-rules=deploy/uap-rules.json --project=PROJECT_ID --location=global

# 4. Bind the UAP to the project that hosts the gateway (this is what activates it)
gcloud iam policy-bindings create records-agent-tools-binding --policy="projects/PROJECT_ID/locations/global/accessPolicies/records-agent-tools" --target-resource="//cloudresourcemanager.googleapis.com/projects/PROJECT_ID" --project=PROJECT_ID --location=global

# 5. Check dry-run decisions in Cloud Audit Logs, then remove iamEnforcementMode and re-import step 2
#    protoPayload.metadata.iapPolicyVersion="v2" protoPayload.serviceName="iap.googleapis.com" resource.labels.project_id="PROJECT_ID"
CMDS
