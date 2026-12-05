import unittest
from unittest.mock import Mock, patch

from factory import CANDIDATE, DIGEST, PREVIEW, RELEASE, Proposal, SyntheticReview
from factory import decide, prompt_for_review, rehearse


class FactoryTests(unittest.TestCase):
    def test_approval_is_requested_after_hold_and_allows_one_mock_release(self):
        read_review = Mock(return_value=SyntheticReview(DIGEST, RELEASE))
        events = rehearse(read_review)
        candidate, preview, denied, hold = [next(events) for _ in range(4)]
        read_review.assert_not_called()
        self.assertEqual(candidate["candidate_digest"], DIGEST)
        self.assertEqual(preview["action"], denied["action"])
        self.assertNotEqual(preview["target"], denied["target"])
        self.assertEqual(preview["candidate_digest"], denied["candidate_digest"])
        self.assertEqual([row["mock_write_count"] for row in (preview, denied, hold)], [1, 1, 1])
        self.assertEqual([row["decision"] for row in (preview, denied, hold)], ["allow", "deny", "hold"])
        self.assertEqual([row["mock_state"] for row in (preview, denied, hold)], ["previewed"] * 3)
        self.assertEqual(hold["mock_release_write_count"], 0)
        review, release = list(events)
        read_review.assert_called_once_with()
        self.assertEqual(review["event"], "synthetic_review_submitted")
        self.assertEqual(review["candidate_digest"], release["candidate_digest"])
        self.assertEqual(review["target"], release["target"])
        self.assertEqual([hold[key] for key in ("action", "target", "candidate_digest")],
                         [release[key] for key in ("action", "target", "candidate_digest")])
        self.assertEqual(release["decision"], "allow")
        self.assertEqual(release["mock_state"], "released")
        self.assertEqual(release["mock_write_count"], 2)
        self.assertEqual(release["mock_release_write_count"], 1)

    def test_no_review_leaves_release_held(self):
        self.assertEqual(list(rehearse(lambda: None))[-1],
                         {"event": "review_absent", "decision": "hold", "mock_release_write_count": 0})

    def test_review_bound_to_different_candidate_or_target_cannot_release(self):
        for review in (SyntheticReview("another-digest", RELEASE), SyntheticReview(DIGEST, PREVIEW)):
            with self.subTest(review=review):
                result = list(rehearse(lambda: review))[-1]
                self.assertEqual(result["decision"], "deny")
                self.assertEqual(result["mock_write_count"], 1)
                self.assertEqual(result["mock_release_write_count"], 0)

    def test_wrong_candidate_action_or_release_target_denied(self):
        for proposal in (Proposal("preview", PREVIEW, "wrong-digest"),
                         Proposal("publish", RELEASE, DIGEST), Proposal("release", PREVIEW, DIGEST)):
            with self.subTest(proposal=proposal):
                self.assertEqual(decide(proposal, SyntheticReview(DIGEST, RELEASE))[0], "deny")

    def test_cli_reviewer_requires_explicit_candidate_confirmation(self):
        for answer in ("", "approve", "approve another-candidate"):
            with self.subTest(answer=answer), patch("builtins.input", return_value=answer), patch("builtins.print") as output:
                self.assertIsNone(prompt_for_review())
                if answer:
                    output.assert_called_once_with("not recognized; release stays held")
                else:
                    output.assert_not_called()
        with patch("builtins.input", return_value=f"  APPROVE {CANDIDATE.upper()} "):
            self.assertEqual(prompt_for_review(), SyntheticReview(DIGEST, RELEASE))
        with patch("builtins.input", side_effect=EOFError), patch("builtins.print") as output:
            self.assertIsNone(prompt_for_review())
            output.assert_called_once_with()
