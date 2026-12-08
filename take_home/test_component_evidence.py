"""Check redacted stored component observations without rerunning cloud requests."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent


class ComponentEvidenceTests(unittest.TestCase):
    def test_model_armor_observations_and_scope(self):
        record = json.loads((ROOT / "live-evidence/model-armor-2026-12-08.json").read_text())
        self.assertEqual(record["mode"], "live_component_smoke")
        self.assertIs(record["full_cloud_workflow_verified"], False)
        self.assertIs(record["agent_builder_integration_verified"], False)
        self.assertIs(record["model_calls_performed"], False)
        self.assertIs(record["floor_settings_changed"], False)
        self.assertEqual([row["path"] for row in record["observations"]],
                         ["sanitizeUserPrompt", "sanitizeModelResponse"])
        for row in record["observations"]:
            self.assertEqual(row["invocation"], "SUCCESS")
            self.assertEqual(row["match"], "NO_MATCH_FOUND")
            self.assertIs(type(row["client_elapsed_ms"]), int)
            self.assertGreater(row["client_elapsed_ms"], 0)
        self.assertIn("absence confirmed", record["cleanup"])
        self.assertIn("actual billed cost unverified", record["cost"]["basis"])
        ledger = (ROOT / "numbers.md").read_text()
        self.assertIn(f'{record["observations"][0]["client_elapsed_ms"]} ms', ledger)
        self.assertIn(f'{record["observations"][1]["client_elapsed_ms"]} ms', ledger)
        self.assertIn(str(record["cost"]["reserved_usd"]), ledger)

    def test_gemini_smoke_remains_a_standalone_observation(self):
        record = json.loads((ROOT / "live-evidence/gemini-2026-12-08.json").read_text())
        self.assertEqual(record["mode"], "live_component_smoke")
        self.assertIs(record["fixed_output_match"], True)
        for key in ("developer_api_key_forwarded", "headless_antigravity_verified",
                    "integrated_screening_verified", "full_cloud_workflow_verified"):
            self.assertIs(record[key], False)
        usage, cost = record["usage"], record["cost"]
        self.assertEqual(usage["input_tokens"] + usage["output_tokens"], usage["total_tokens"])
        self.assertAlmostEqual((usage["input_tokens"] * cost["input_usd_per_million_tokens"] +
                                usage["output_tokens"] * cost["output_usd_per_million_tokens"]) / 1_000_000,
                               cost["list_estimate_usd"], places=12)
        self.assertIs(cost["actual_billed_cost_verified"], False)
        self.assertIn(f'{record["client_elapsed_ms"]:,} ms', (ROOT / "numbers.md").read_text())

    def test_explicit_screened_model_path_stays_bounded(self):
        record = json.loads((ROOT / "live-evidence/screened-gemini-2026-12-08.json").read_text())
        self.assertEqual(record["mode"], "live_component_smoke")
        self.assertIs(record["prompt_screen"]["explicit_clean"], True)
        self.assertIs(record["response_screen"]["explicit_clean"], True)
        self.assertIs(record["accepted"], True)
        request = record["model_request"]
        self.assertIs(request["bounded_fixed_output_match"], True)
        self.assertEqual(request["input_tokens"] + request["output_tokens"], request["total_tokens"])
        for key in ("floor_settings_changed", "developer_api_key_forwarded", "agent_tools_used",
                    "headless_antigravity_verified", "hosted_agent_runtime_verified", "full_cloud_workflow_verified"):
            self.assertIs(record[key], False)
        self.assertIn("absence confirmed", record["cleanup"])
        self.assertIs(record["cost"]["actual_billed_cost_verified"], False)
        ledger = (ROOT / "numbers.md").read_text()
        for stage in ("prompt_screen", "model_request", "response_screen"):
            self.assertIn(f'{record[stage]["client_elapsed_ms"]:,} ms', ledger)
