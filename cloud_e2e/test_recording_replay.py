import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from cloud_e2e.recording_replay import main


def fixture(mode="local_mock"):
    return {"version": 1, "mode": mode, "synthetic_workload": True,
            "run_slot": 1, "events": [{"sequence": 1, "source": "synthetic_log",
                                      "stage": "approval", "status": "held",
                                      "subject_slot": 1, "count": 0}]}


class ReplayTests(unittest.TestCase):
    def test_replay_is_watermarked_and_timing_not_a_claim(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.json"
            source.write_text(json.dumps(fixture()), encoding="utf-8")
            dest = root / "output"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(source), str(dest)]), 0)
            cast = (dest / "editorial-replay.cast").read_text()
            srt = (dest / "editorial-replay.srt").read_text()
            self.assertEqual(json.loads(cast.splitlines()[0])["version"], 2)
            self.assertIn("NOT AN ORIGINAL CLOUD RECORDING", cast)
            self.assertIn("LOCAL MOCK", cast)
            self.assertIn("LOCAL MOCK / EDITORIAL REPLAY", srt)
            self.assertNotIn("run_slot", cast)
            self.assertNotIn("subject_slot", cast)

    def test_unknown_fields_rejected_before_output_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.json"
            source.write_text(json.dumps(dict(fixture(), raw="private input")))
            dest = root / "output"
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                self.assertEqual(main([str(source), str(dest)]), 1)
            self.assertFalse(dest.exists())
            self.assertNotIn("private input", errors.getvalue())
