"""Offline lifecycle contract tests (standard library unittest)."""

import unittest

from blueprint_rehearsal import AFTER, BEFORE, RELEASE_TARGET, TARGET, Candidate, Check
from cloud_e2e.workflow import Approval, FakeProvider, IssueEvent, TTL_SECONDS, run_workflow


class WorkflowTests(unittest.TestCase):
    def test_default_holds_and_tears_down(self):
        provider = FakeProvider()
        result = run_workflow(provider)
        self.assertEqual(result["outcome"], "held_unapproved")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["simulated_release_count"], 0)
        self.assertFalse(result["live_cloud_verified"])
        self.assertEqual([call[0] for call in provider.calls], [
            "provision", "sandbox", "propose", "independent_check", "propose",
            "independent_check", "teardown",
        ])
        self.assertEqual(provider.calls[2][3], ())
        self.assertEqual(provider.calls[4][3], ("expected_banner",))
        scope = provider.calls[0][1]
        self.assertEqual(scope.ttl_seconds, TTL_SECONDS)
        self.assertTrue(all(call[1] == scope for call in provider.calls))
        self.assertEqual(set(event["stage"] for event in result["trace"]), set(range(1, 6)))
        self.assertTrue(all(event["mode"] == "offline_dry_run" for event in result["trace"]))

    def test_external_approval_binds_checked_digest_and_target(self):
        provider = FakeProvider()
        review_calls = []

        def approve(issue_id, digest, target):
            review_calls.append((issue_id, digest, target))
            return Approval(issue_id, digest, target)

        result = run_workflow(provider, reviewer=approve)
        digest = Candidate(TARGET, BEFORE, AFTER).digest
        self.assertEqual(result["outcome"], "simulated_release")
        self.assertEqual(result["simulated_release_count"], 1)
        self.assertEqual(review_calls, [(IssueEvent().issue_id, digest, RELEASE_TARGET)])
        self.assertEqual(provider.calls[-2][0], "mock_release")
        self.assertEqual(provider.calls[-2][2:], (digest, RELEASE_TARGET))
        self.assertEqual(provider.calls[-1][0], "teardown")

    def test_wrong_approval_binding_never_releases(self):
        for reviewer in (
            lambda issue, digest, target: Approval(issue, "wrong-digest", target),
            lambda issue, digest, target: Approval(issue, digest, "wrong-target"),
            lambda issue, digest, target: Approval("wrong-issue", digest, target),
        ):
            with self.subTest(reviewer=reviewer):
                provider = FakeProvider()
                result = run_workflow(provider, reviewer=reviewer)
                self.assertEqual(result["outcome"], "rejected_approval")
                self.assertEqual(result["simulated_release_count"], 0)
                self.assertEqual(provider.calls[-1][0], "teardown")
                self.assertNotIn("mock_release", [call[0] for call in provider.calls])

    def test_unknown_issue_or_target_never_provisions(self):
        for kwargs in (
            {"issue": IssueEvent("other")},
            {"issue": IssueEvent(target="other")},
            {"release_target": "other"},
        ):
            with self.subTest(kwargs=kwargs):
                provider = FakeProvider()
                result = run_workflow(provider, **kwargs)
                self.assertEqual(result["outcome"], "rejected_scope")
                self.assertEqual(provider.calls, [])

    def test_repair_is_bounded(self):
        class AlwaysWrong(FakeProvider):
            def propose(self, scope, attempt, feedback):
                return super().propose(scope, 1, feedback)

        provider = AlwaysWrong()
        result = run_workflow(provider, reviewer=self.fail)
        self.assertEqual(result["outcome"], "check_failed")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(provider.calls[-1][0], "teardown")

    def test_unknown_candidate_is_denied(self):
        class WrongCandidate(FakeProvider):
            def propose(self, scope, attempt, feedback):
                return Candidate("other", BEFORE, AFTER)

        provider = WrongCandidate()
        result = run_workflow(provider)
        self.assertEqual(result["outcome"], "rejected_scope")
        self.assertEqual(provider.calls[-1][0], "teardown")

    def test_checker_cannot_claim_false_pass(self):
        class MisleadingChecker(FakeProvider):
            def independent_check(self, scope, candidate):
                return Check(candidate.digest, ())

        provider = MisleadingChecker()
        result = run_workflow(provider)
        self.assertEqual(result["outcome"], "rejected_check")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(provider.calls[-1][0], "teardown")

    def test_partial_provision_error_still_tears_down(self):
        class PartialProvider(FakeProvider):
            def provision(self, scope):
                super().provision(scope)
                raise RuntimeError("not included in trace")

        provider = PartialProvider()
        result = run_workflow(provider)
        self.assertEqual(result["outcome"], "provider_error")
        self.assertEqual([call[0] for call in provider.calls], ["provision", "teardown"])
        self.assertNotIn("not included in trace", str(result))

    def test_teardown_failure_is_not_success(self):
        class TeardownFailure(FakeProvider):
            def teardown(self, scope):
                raise RuntimeError()

        result = run_workflow(TeardownFailure())
        self.assertEqual(result["outcome"], "teardown_error")
        self.assertEqual(result["teardown"], "failed")

    def test_each_run_has_its_own_scope(self):
        provider = FakeProvider()
        run_workflow(provider)
        run_workflow(provider)
        scopes = [call[1] for call in provider.calls if call[0] == "provision"]
        self.assertNotEqual(scopes[0].run_id, scopes[1].run_id)


if __name__ == "__main__":
    unittest.main()
