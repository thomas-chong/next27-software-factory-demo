"""Offline unit tests with synthetic resources and fake provider operations."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from cloud_e2e.cloud_primitives import (
    build_image_digest, rollout_evidence, sandbox_lifecycle, sanitize_banner,
)


LOCATION = "projects/example/locations/us-central1"
TEMPLATE = LOCATION + "/templates/banner"
ENGINE = LOCATION + "/reasoningEngines/engine"
SANDBOX_TEMPLATE = ENGINE + "/sandboxEnvironmentTemplates/template"
SANDBOX = ENGINE + "/sandboxEnvironments/session"
ROLLOUT = LOCATION + "/deliveryPipelines/pipeline/releases/release/rollouts/rollout"
DIGEST = "sha256:" + "a" * 64
IMAGE = "example.invalid/banner:preview"


class CloudPrimitivesTest(unittest.TestCase):
    def test_armor_requests(self):
        post = Mock(return_value={"sanitizationResult": {
            "invocationResult": "SUCCESS", "filterMatchState": "NO_MATCH_FOUND"}})
        self.assertEqual(sanitize_banner(post, TEMPLATE), "allow")
        post.assert_called_once_with("/v1/" + TEMPLATE + ":sanitizeUserPrompt",
                                     {"userPromptData": {"text": "Ready for preview"}})
        post.reset_mock()
        self.assertEqual(sanitize_banner(post, TEMPLATE, response=True), "allow")
        post.assert_called_once_with("/v1/" + TEMPLATE + ":sanitizeModelResponse",
                                     {"modelResponseData": {"text": "Ready for preview"}})

    def test_armor_requires_explicit_success(self):
        for payload, expected in [
            ({"invocationResult": "SUCCESS", "filterMatchState": "MATCH_FOUND"}, "blocked"),
            ({"invocationResult": "PARTIAL", "filterMatchState": "NO_MATCH_FOUND"}, "indeterminate"),
            ({"invocationResult": "FAILURE", "filterMatchState": "NO_MATCH_FOUND"}, "indeterminate"),
            ({"filterMatchState": "NO_MATCH_FOUND"}, "indeterminate"),
            ({"invocationResult": "SUCCESS"}, "indeterminate"),
            (None, "indeterminate"),
        ]:
            with self.subTest(payload=payload):
                self.assertEqual(sanitize_banner(Mock(return_value={"sanitizationResult": payload}),
                                                 TEMPLATE), expected)

    def test_sandbox_create_and_cleanup(self):
        create = Mock(return_value=SimpleNamespace(response=SimpleNamespace(
            name=SANDBOX, expire_time="2030-01-01T00:05:00Z")))
        delete = Mock()
        self.assertEqual(sandbox_lifecycle(create, delete, ENGINE, SANDBOX_TEMPLATE),
                         {"name": SANDBOX, "ttl_seconds": 300, "cleanup": "delete_submitted"})
        create.assert_called_once_with(name=ENGINE, config={
            "sandbox_environment_template": SANDBOX_TEMPLATE,
            "display_name": "inert-banner-sandbox", "ttl": "300s"})
        delete.assert_called_once_with(name=SANDBOX)

    def test_sandbox_scope_and_ttl_checked_before_create(self):
        create, delete = Mock(), Mock()
        for ttl in (0, 301, True, "300"):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                sandbox_lifecycle(create, delete, ENGINE, SANDBOX_TEMPLATE, ttl_seconds=ttl)
        with self.assertRaises(ValueError):
            sandbox_lifecycle(create, delete, ENGINE, SANDBOX_TEMPLATE.replace("/engine/", "/other/"))
        create.assert_not_called()
        delete.assert_not_called()

    def test_sandbox_missing_expiration_still_deletes(self):
        create = Mock(return_value=SimpleNamespace(response=SimpleNamespace(
            name=SANDBOX, expire_time=None)))
        delete = Mock()
        with self.assertRaises(ValueError):
            sandbox_lifecycle(create, delete, ENGINE, SANDBOX_TEMPLATE)
        delete.assert_called_once_with(name=SANDBOX)

    def test_sandbox_does_not_delete_unrelated_resource(self):
        create = Mock(return_value=SimpleNamespace(response=SimpleNamespace(
            name=SANDBOX.replace("/engine/", "/other/"), expire_time="synthetic")))
        delete = Mock()
        with self.assertRaises(ValueError):
            sandbox_lifecycle(create, delete, ENGINE, SANDBOX_TEMPLATE)
        delete.assert_not_called()

    def test_build_requires_successful_unambiguous_digest(self):
        image = {"name": IMAGE, "digest": DIGEST}
        build = {"status": "SUCCESS", "results": {"images": [image]}}
        self.assertEqual(build_image_digest(build, IMAGE), DIGEST)
        for bad in [
            {**build, "status": "WORKING"},
            {"status": "SUCCESS"},
            {**build, "results": {"images": [image, image]}},
            {**build, "results": {"images": [{**image, "digest": "latest"}]}},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                build_image_digest(bad, IMAGE)
        with self.assertRaises(ValueError):
            build_image_digest(build, "unrelated")

    def test_rollout_read_only_preserves_pending_approval(self):
        evidence = {"name": ROLLOUT, "state": "PENDING_APPROVAL", "approvalState": "NEEDS_APPROVAL"}
        get = Mock(return_value=evidence)
        self.assertEqual(rollout_evidence(get, ROLLOUT), evidence)
        get.assert_called_once_with("/v1/" + ROLLOUT)
        for bad in ({**evidence, "approvalState": None}, {**evidence, "name": "different"}):
            with self.assertRaises(ValueError):
                rollout_evidence(Mock(return_value=bad), ROLLOUT)


if __name__ == "__main__":
    unittest.main()
