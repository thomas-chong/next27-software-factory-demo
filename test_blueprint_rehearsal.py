"""Offline tests of the local_mock model (no cloud calls)."""
import unittest
from dataclasses import replace

from blueprint_rehearsal import (
    AFTER, BEFORE, RELEASE_TARGET, TARGET, Candidate, Check, Review,
    SyntheticApproval, check, rehearse, release_gate, review,
)


class BlueprintTests(unittest.TestCase):
    def setUp(self):
        self.candidate = Candidate(TARGET, BEFORE, AFTER)
        self.evidence = check(self.candidate)
        self.review = review(self.candidate, self.evidence)
        self.approval = SyntheticApproval(self.candidate.digest, RELEASE_TARGET)

    def test_five_stages_retry_and_release(self):
        run = rehearse()
        self.assertEqual(run, rehearse())
        trace = run["trace"]
        self.assertEqual({e["stage"] for e in trace}, {1, 2, 3, 4, 5})
        self.assertEqual([e["mode"] for e in trace], ["local_mock"] * len(trace))
        self.assertEqual([e["sequence"] for e in trace], list(range(1, len(trace) + 1)))
        self.assertEqual([e["passed"] for e in trace if e["event"] == "independent_check"],
                         [False, True])
        self.assertEqual([e["decision"] for e in trace if e["event"] == "release_gate"],
                         ["hold_unapproved", "allow_mock_release"])
        names = [e["event"] for e in trace]
        self.assertLess(names.index("independent_review"), names.index("synthetic_approval"))
        self.assertLess(names.index("synthetic_approval"), names.index("mock_release"))
        self.assertEqual(run["mock_releases"], [self.candidate.digest])
        self.assertEqual(trace[-1]["attempts"], 2)
        self.assertEqual(trace[-1]["mock_release_count"], 1)

    def test_wrong_target_denied(self):
        self.assertEqual(release_gate(self.candidate, self.evidence, self.review,
                                      self.approval, "other-release"), "deny_wrong_target")
        wrong = replace(self.candidate, target="other/banner.txt")
        self.assertIn("fixed_target", check(wrong).failures)
        self.assertEqual(release_gate(wrong, check(wrong), Review(wrong.digest, True),
                                      SyntheticApproval(wrong.digest, RELEASE_TARGET),
                                      RELEASE_TARGET), "deny_wrong_target")

    def test_unapproved_is_held(self):
        run = rehearse(approver=lambda *_: None)
        self.assertEqual(run["outcome"], "hold_unapproved")
        self.assertEqual(run["mock_releases"], [])

    def test_approval_digest_and_target_binding(self):
        for bad in (replace(self.approval, digest="stale"),
                    replace(self.approval, target="other-release")):
            with self.subTest(bad=bad):
                run = rehearse(approver=lambda *_: bad)
                self.assertEqual(run["outcome"], "deny_approval_binding")
                self.assertEqual(run["mock_releases"], [])

    def test_digest_changes_with_all_candidate_fields(self):
        for field in ("target", "before", "after"):
            with self.subTest(field=field):
                self.assertNotEqual(self.candidate.digest,
                                    replace(self.candidate, **{field: "different"}).digest)

    def test_check_failure_escalates_after_one_retry(self):
        calls = []

        def always_bad(attempt, feedback):
            calls.append((attempt, feedback))
            return replace(self.candidate, after="not ready")

        def must_not_run(*_):
            self.fail("review/approval must not run after two failed checks")

        run = rehearse(proposer=always_bad, reviewer=must_not_run, approver=must_not_run)
        self.assertEqual(calls, [(1, ()), (2, ("expected_banner",))])
        self.assertEqual(run["outcome"], "escalated")
        self.assertEqual(run["mock_releases"], [])
        self.assertEqual(run["trace"][-1]["attempts"], 2)

    def test_stale_or_falsely_passing_check_does_not_release(self):
        for checker in (lambda c: Check("stale", ()), lambda c: Check(c.digest, ())):
            with self.subTest(checker=checker):
                run = rehearse(proposer=lambda *_: replace(self.candidate, after="wrong"),
                               checker=checker)
                self.assertEqual(run["outcome"], "escalated")
                self.assertEqual(run["mock_releases"], [])

    def test_failed_or_stale_review_denied(self):
        for bad in (Review(self.candidate.digest, False), Review("stale", True)):
            with self.subTest(bad=bad):
                run = rehearse(reviewer=lambda *_: bad)
                self.assertEqual(run["outcome"], "deny_review")
                self.assertEqual(run["mock_releases"], [])
                self.assertNotIn("synthetic_approval", [e["event"] for e in run["trace"]])

    def test_gate_rechecks_failed_check(self):
        bad = replace(self.candidate, before="unexpected")
        self.assertEqual(release_gate(bad, Check(bad.digest, ()), Review(bad.digest, True),
                                      SyntheticApproval(bad.digest, RELEASE_TARGET),
                                      RELEASE_TARGET), "deny_check")


if __name__ == "__main__":
    unittest.main()
