"""Offline structural checks; not a Google Cloud schema or deployment test."""
import io
import json
import unittest
from pathlib import Path
from unittest.mock import Mock

import yaml

from take_home.banner_service import BANNER, BannerHandler

ROOT = Path(__file__).resolve().parent


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if key in result:
            raise ValueError(f"Duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def load(name):
    text = (ROOT / name).read_text()
    if "not yet run on Google Cloud" not in text:
        raise ValueError(f"Missing cloud evidence disclaimer: {name}")
    return list(yaml.load_all(text, Loader=UniqueLoader))


class PipelineTests(unittest.TestCase):
    def test_yaml_lint_and_headless_claim_scope(self):
        for path in ROOT.glob("*.yaml"):
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"), path.name)
            self.assertNotIn("\t", text, path.name)
            self.assertTrue(all(line == line.rstrip() for line in text.splitlines()), path.name)
            load(path.name)  # duplicate-key rejection and parse check
        result = json.loads((ROOT / "headless-local-result.json").read_text())
        self.assertEqual(result["status"], "blocked_before_model_request")
        self.assertIs(result["model_request_performed"], False)
        self.assertIs(result["fix_performed"], False)
        self.assertIs(result["sandbox_ttl_measurement_available"], False)
        self.assertIs(result["container"]["model_key_forwarded"], False)

    def test_build_only_builds_fixed_banner(self):
        build, = load("cloudbuild.yaml")
        image = "us-central1-docker.pkg.dev/${PROJECT_ID}/next27-sf-banner/banner:${BUILD_ID}"
        self.assertEqual(build, {
            "steps": [{"name": "gcr.io/cloud-builders/docker", "args": [
                "build", "-f", "Dockerfile", "-t", image, "."]}],
            "images": [image], "timeout": "300s",
        })
        dockerfile = (ROOT / "Dockerfile").read_text().splitlines()
        self.assertEqual(dockerfile[1:], ["FROM python:3.12-slim", "WORKDIR /app",
                         "COPY banner_service.py /app/banner_service.py", "USER 65532:65532",
                         "EXPOSE 8080", 'CMD ["python", "-I", "/app/banner_service.py"]'])

    def test_serial_targets_require_human_release_approval(self):
        pipeline, preview, release = load("clouddeploy.yaml")
        self.assertEqual(pipeline, {
            "apiVersion": "deploy.cloud.google.com/v1", "kind": "DeliveryPipeline",
            "metadata": {"name": "next27-sf-banner-demo"}, "serialPipeline": {"stages": [
                {"targetId": "next27-sf-banner-preview", "profiles": ["preview"]},
                {"targetId": "next27-sf-banner-release", "profiles": ["release"]},
            ]},
        })
        for name, target in [("preview", preview), ("release", release)]:
            expected = {"apiVersion": "deploy.cloud.google.com/v1", "kind": "Target",
                        "metadata": {"name": f"next27-sf-banner-{name}"},
                        "run": {"location": "projects/PROJECT_ID/locations/us-central1"}}
            if name == "release":
                expected["requireApproval"] = True
            self.assertEqual(target, expected)

    def test_profile_and_service_scope(self):
        config, = load("skaffold.yaml")
        self.assertEqual(config, {
            "apiVersion": "skaffold/v4beta7", "kind": "Config", "metadata": {"name": "next27-sf-banner-demo"},
            "deploy": {"cloudrun": {}},
            "profiles": [{"name": name, "manifests": {"rawYaml": [f"{name}-service.yaml"]}}
                         for name in ("preview", "release")],
        })
        # Both profiles expose the same image placeholder. Cloud Deploy must substitute
        # the externally verified immutable digest once at release creation; these
        # local checks do not simulate provider rendering or enforce release inputs.
        for name in ("preview", "release"):
            service, = load(f"{name}-service.yaml")
            self.assertEqual(service, {
                "apiVersion": "serving.knative.dev/v1", "kind": "Service",
                "metadata": {"name": f"next27-sf-banner-{name}", "annotations": {
                    "run.googleapis.com/ingress": "internal", "run.googleapis.com/invoker-iam-disabled": "false",
                    "run.googleapis.com/minScale": "0", "run.googleapis.com/maxScale": "1"}},
                "spec": {"template": {"spec": {"serviceAccountName": f"{name.upper()}_RUNTIME_SERVICE_ACCOUNT",
                    "timeoutSeconds": 30, "containers": [{"image": "banner", "ports": [{"containerPort": 8080}]}]}}},
            })

    def test_banner_without_network(self):
        for path, status, body in [("/", 200, BANNER), ("/other", 404, b"Not found\n")]:
            handler = object.__new__(BannerHandler)
            handler.path = path
            handler.send_response = Mock()
            handler.send_header = Mock()
            handler.end_headers = Mock()
            handler.wfile = io.BytesIO()
            handler.do_GET()
            handler.send_response.assert_called_once_with(status)
            handler.send_header.assert_any_call("Content-Length", str(len(body)))
            self.assertEqual(handler.wfile.getvalue(), body)

    def test_duplicate_yaml_keys_rejected(self):
        with self.assertRaises(ValueError):
            yaml.load("a: 1\na: 2\n", Loader=UniqueLoader)


if __name__ == "__main__":
    unittest.main()
