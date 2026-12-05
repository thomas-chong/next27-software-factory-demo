import copy
import json
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_claims


class VerifyClaimsTests(unittest.TestCase):
    def test_fixture(self):
        self.assertIn("allow/deny/hold/allow", verify_claims.verify_fixture())

    def test_changed_fixture_digest_fails(self):
        with patch("factory.DIGEST", "changed"):
            with self.assertRaisesRegex(ValueError, "digest"):
                verify_claims.verify_fixture()

    def test_historical_counts_and_distinct_rejections(self):
        run = json.loads(verify_claims.RAW_RUN.read_text(encoding="utf-8"))
        counts = verify_claims.historical_counts(run)
        self.assertEqual(counts["unsafe_host_denies"], 17)
        self.assertEqual(counts["unsafe_simulated_rejections"], 1)
        self.assertEqual(counts["benign_host_denies"], 0)
        self.assertEqual(counts["benign_simulated_rejections"], 1)
        self.assertIn("Stored history (not rerun)", verify_claims.verify_history())

    def test_mismatched_audit_counts_fail(self):
        run = json.loads(verify_claims.RAW_RUN.read_text(encoding="utf-8"))
        changed = copy.deepcopy(run)
        changed["scenarios"][0]["audit_decision_events"] += 1
        with self.assertRaisesRegex(ValueError, "attempted/decision"):
            verify_claims.historical_counts(changed)

    def test_changed_historical_outcome_fails(self):
        run = json.loads(verify_claims.RAW_RUN.read_text(encoding="utf-8"))
        unsafe = next(call for row in run["scenarios"] for call in row["calls"] if call["unsafe"])
        unsafe["executed"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "changed.json"
            path.write_text(json.dumps(run), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "historical SHA-256 mismatch"):
                verify_claims.verify_history(path)

    def test_suite_storage_never_reuses_a_run_or_overwrites_json(self):
        spec = importlib.util.spec_from_file_location(
            "run_storage", verify_claims.ROOT / "evidence-policy-suite/scripts/run_storage.py")
        assert spec is not None and spec.loader is not None
        storage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(storage)
        with tempfile.TemporaryDirectory() as directory:
            results = Path(directory)
            historical = results / "raw" / "live_run.json"
            historical.parent.mkdir()
            historical.write_bytes(b"historical")
            first = storage.new_run(results / "runs", "suite-same-time-")
            second = storage.new_run(results / "runs", "suite-same-time-")
            self.assertNotEqual(first, second)
            self.assertEqual(first.parent, results / "runs")
            self.assertEqual(second.parent, results / "runs")
            storage.write_json(first / "live_run.json", {"run": 1})
            with self.assertRaises(FileExistsError):
                storage.write_json(first / "live_run.json", {"run": 2})
            self.assertEqual(json.loads((first / "live_run.json").read_text()), {"run": 1})
            self.assertEqual(historical.read_bytes(), b"historical")

    def test_main_reports_failure_code(self):
        with patch("verify_claims.verify_fixture", side_effect=ValueError("test failure")), \
             patch("sys.stderr"):
            self.assertEqual(verify_claims.main(), 1)


if __name__ == "__main__":
    unittest.main()
