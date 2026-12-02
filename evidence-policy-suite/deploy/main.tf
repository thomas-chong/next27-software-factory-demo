# NOT APPLIED. Terraform equivalent of steps 3-4 in commands.sh (UAP + project binding).
# Source: https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-iam-policies-uap (read 2026-11-07)
variable "project_id" { type = string }
variable "region" { type = string }
variable "agent_principal" {
  type        = string
  description = "Agent Identity principal of the records agent"
}

locals {
  mcp_server = "projects/${var.project_id}/locations/${var.region}/mcpServers/synthetic-records"
}

resource "google_iam_project_access_policy" "records_agent_tools" {
  project          = var.project_id
  location         = "global"
  access_policy_id = "records-agent-tools"
  display_name     = "Records agent: MCP tool allowlist, delete denied"
  details {
    rules {
      effect      = "ALLOW"
      description = "Allow read_record and update_record on the registered synthetic-records MCP server"
      principals  = [var.agent_principal]
      operation { permissions = ["iap.googleapis.com/resources.egressViaIAP"] }
      conditions {
        service    = "iap.googleapis.com"
        expression = "destination.agent_registry.mcp_server.name == '${local.mcp_server}' && destination.agent_registry.mcp_server.tool.name in ['read_record', 'update_record']"
      }
    }
    rules {
      effect      = "DENY"
      description = "Deny delete_record and any destructive tool (deny overrides allow)"
      principals  = [var.agent_principal]
      operation { permissions = ["iap.googleapis.com/resources.egressViaIAP"] }
      conditions {
        service    = "iap.googleapis.com"
        expression = "destination.agent_registry.mcp_server.tool.name == 'delete_record' || destination.agent_registry.mcp_server.tool.annotations.destructive_hint == true"
      }
    }
  }
}

resource "google_iam_projects_policy_binding" "records_agent_tools" {
  project           = var.project_id
  location          = "global"
  policy_binding_id = "records-agent-tools-binding"
  policy_kind       = "ACCESS"
  policy            = "projects/${var.project_id}/locations/global/accessPolicies/${google_iam_project_access_policy.records_agent_tools.access_policy_id}"
  target {
    resource = "//cloudresourcemanager.googleapis.com/projects/${var.project_id}"
  }
}
