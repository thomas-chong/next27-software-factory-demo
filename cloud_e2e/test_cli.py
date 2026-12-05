"""Tests for explicit dry-run and unverified-live behavior."""
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from cloud_e2e import __main__ as cli


class CliTests(unittest.TestCase):
    def run_offline(self, extra=()):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = cli.main(["--dry-run", *extra])
        self.assertEqual(result, 0)
        value = json.loads(out.getvalue())
        self.assertEqual(value["mode"], "offline_dry_run")
        self.assertIs(value["live_cloud_verified"], False)
        return value

    def test_default_holds(self):
        value = self.run_offline()
        self.assertEqual(value["outcome"], "held_unapproved")
        self.assertEqual(value["simulated_release_count"], 0)

    def test_explicit_synthetic_approval(self):
        value = self.run_offline(["--simulate-approval"])
        self.assertEqual(value["outcome"], "simulated_release")
        self.assertEqual(value["simulated_release_count"], 1)

    def test_live_never_runs_provider(self):
        with patch.object(cli, "run_workflow") as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                cli.main(["--live"])
        self.assertNotEqual(error.exception.code, 0)
        run.assert_not_called()

    def test_declarative_plan_is_not_live_evidence(self):
        plan = json.loads(Path(__file__).with_name("resource-plan.json").read_text())
        self.assertIs(plan["cloud_verified"], False)
        self.assertEqual(plan["mode"], "planned_unverified")
        self.assertEqual(plan["max_repair_rounds"], 1)
        self.assertLessEqual(plan["sandbox_ttl_seconds"], 300)
        ids = [item["id"] for item in plan["resources"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(item["state"] == "planned" and item["cleanup"] for item in plan["resources"]))
        self.assertIn("project Binary Authorization policy", plan["excluded_pending_reviewer"])
        self.assertIn("Model Armor floor settings", plan["excluded_pending_reviewer"])
