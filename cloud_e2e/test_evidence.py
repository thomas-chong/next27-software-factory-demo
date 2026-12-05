import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cloud_e2e.evidence import EvidenceError, read_export, recording_manifest, sanitize


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.export = {
            "version": 1, "mode": "local_mock", "synthetic_workload": True,
            "run_slot": 2,
            "events": [
                {"sequence": 1, "source": "synthetic_trace", "stage": "check",
                 "status": "failed", "subject_slot": 3, "count": 1},
                {"sequence": 2, "source": "synthetic_log", "stage": "approval",
                 "status": "held", "subject_slot": 3, "count": 0},
            ],
        }

    def test_pseudonyms_and_status_preserved(self):
        public = sanitize(self.export)
        self.assertEqual(public["run"], "run-002")
        self.assertEqual([e["subject"] for e in public["events"]], ["subject-003"] * 2)
        self.assertEqual([e["status"] for e in public["events"]], ["failed", "held"])
        self.assertNotIn("subject_slot", public["events"][0])
        self.assertEqual(public["provenance"], "operator_asserted_not_verified")

    def test_modes_not_relabelled(self):
        for mode, watermark in (("local_mock", "NOT CLOUD EVIDENCE"),
                                ("cloud_measured", "NOT INDEPENDENTLY VERIFIED")):
            with self.subTest(mode=mode):
                self.export["mode"] = mode
                plan = recording_manifest(sanitize(self.export))
                self.assertEqual(plan["mode"], mode)
                self.assertIn(watermark, plan["watermark"])
                self.assertFalse(plan["recording_created"])
                self.assertFalse(plan["publication_authorized"])
                self.assertEqual(len(plan["captions"]), 2)

    def test_rejects_unknown_or_unsafe_fields(self):
        for field, value in (("project", "private-project"), ("url", "https://example.invalid/"),
                             ("principal", "person@example.invalid"), ("ip", "192.0.2.1"),
                             ("token", "example-not-a-real-key")):
            with self.subTest(field=field):
                bad = copy.deepcopy(self.export)
                bad["events"][0][field] = value
                with self.assertRaises(EvidenceError):
                    sanitize(bad)

    def test_requires_explicit_nonempty_typed_evidence(self):
        for field, value in (("version", True), ("mode", "live"), ("synthetic_workload", False),
                             ("run_slot", "private-id"), ("events", [])):
            with self.subTest(field=field):
                bad = dict(self.export, **{field: value})
                with self.assertRaises(EvidenceError):
                    sanitize(bad)
        for field, value in (("sequence", 5), ("source", "raw_log"), ("stage", "arbitrary"),
                             ("status", "arbitrary"), ("subject_slot", 1000), ("count", True)):
            with self.subTest(field=field):
                bad = copy.deepcopy(self.export)
                bad["events"][0][field] = value
                with self.assertRaises(EvidenceError):
                    sanitize(bad)

    def test_rejects_duplicate_keys_and_cli_does_not_echo_raw_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('{"mode":"local_mock","mode":"cloud_measured"}')
            with self.assertRaises(EvidenceError):
                read_export(path)
            path.write_text(json.dumps(dict(self.export, private_field="DO-NOT-ECHO-THIS")))
            result = subprocess.run([sys.executable, str(Path(__file__).with_name("evidence.py")),
                                     "sanitize", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("DO-NOT-ECHO-THIS", result.stderr)
            self.assertNotIn("private_field", result.stderr)
            path.write_text(json.dumps(self.export))
            result = subprocess.run([sys.executable, str(Path(__file__).with_name("evidence.py")),
                                     "recording-plan", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["kind"], "recording_dry_run")


if __name__ == "__main__":
    unittest.main()
