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
