"""Scoped Google Cloud request and evidence primitives; live transport is untested.

Only an explicitly supplied trusted callable can invoke a provider. This module
has no authentication, SDK imports, execution tools, or deployment actions.
Model Armor and build/deploy evidence use REST JSON field names; sandbox
lifecycle uses the documented Agent Platform SDK call shape.
"""

from collections.abc import Callable, Mapping
import re

from blueprint_rehearsal import AFTER

_RESOURCE_ID = r"[A-Za-z0-9_-]+"
_LOCATION = rf"projects/{_RESOURCE_ID}/locations/{_RESOURCE_ID}"
_ENGINE = rf"{_LOCATION}/reasoningEngines/{_RESOURCE_ID}"
_ROLLOUT = (rf"{_LOCATION}/deliveryPipelines/{_RESOURCE_ID}"
            rf"/releases/{_RESOURCE_ID}/rollouts/{_RESOURCE_ID}")
_SHA256 = r"sha256:[0-9a-f]{64}"
MAX_TTL_SECONDS = 300


def _require_name(name: str, pattern: str) -> None:
    if not isinstance(name, str) or re.fullmatch(pattern, name) is None:
        raise ValueError("invalid resource name")


def sanitize_banner(post: Callable[[str, dict], Mapping], template: str,
                    *, response: bool = False) -> str:
    """Return explicit allow, blocked or indeterminate; only fixed inert text.

    The injected post takes a relative REST path and JSON body. The caller must
    bind it to the correct regional Model Armor endpoint before any live use.
    https://docs.cloud.google.com/model-armor/sanitize-prompts-responses
    """
    _require_name(template, rf"{_LOCATION}/templates/{_RESOURCE_ID}")
    method, field = ("sanitizeModelResponse", "modelResponseData") if response else (
        "sanitizeUserPrompt", "userPromptData")
    result = post(f"/v1/{template}:{method}", {field: {"text": AFTER}})
    if not isinstance(result, Mapping):
        return "indeterminate"
    verdict = result.get("sanitizationResult")
    if not isinstance(verdict, Mapping):
        return "indeterminate"
    if verdict.get("invocationResult") != "SUCCESS":
        return "indeterminate"
    state = verdict.get("filterMatchState")
    if state == "MATCH_FOUND":
        return "blocked"
    if state == "NO_MATCH_FOUND":
        return "allow"
    return "indeterminate"


def sandbox_lifecycle(create: Callable, delete: Callable, engine: str,
                      template: str, *, ttl_seconds: int = MAX_TTL_SECONDS) -> dict:
    """Create and immediately delete an idle sandbox; no workload is submitted.

    Inject documented SDK-bound create/delete methods. The create method must
    return a completed operation with response.name and response.expire_time.
    TTL protects against failure before a resource name becomes available.
    Delete submission is not proof of completed cleanup.
    https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/computer-use-quickstart
    https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox/manage-sandboxes
    """
    _require_name(engine, _ENGINE)
    _require_name(template, re.escape(engine) + rf"/sandboxEnvironmentTemplates/{_RESOURCE_ID}")
    if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= MAX_TTL_SECONDS:
        raise ValueError("sandbox TTL outside demo bound")
    operation = create(name=engine, config={
        "sandbox_environment_template": template,
        "display_name": "inert-banner-sandbox",
        "ttl": f"{ttl_seconds}s",
    })
    sandbox = operation.response
    name = sandbox.name
    _require_name(name, re.escape(engine) + rf"/sandboxEnvironments/{_RESOURCE_ID}")
    try:
        expiration = sandbox.expire_time
        if not expiration:
            raise ValueError("missing sandbox expiration evidence")
        return {"name": name, "ttl_seconds": ttl_seconds,
                "cleanup": "delete_submitted"}
    finally:
        delete(name=name)


def build_image_digest(build: Mapping, image_name: str) -> str:
    """Extract an exact image's digest from a successful Build REST resource.

    https://docs.cloud.google.com/build/docs/view-build-results
    """
    if build.get("status") != "SUCCESS":
        raise ValueError("build not successful")
    results = build.get("results")
    images = results.get("images") if isinstance(results, Mapping) else None
    if not isinstance(images, list):
        raise ValueError("missing build results images")
    matches = [image.get("digest") for image in images
               if isinstance(image, Mapping) and image.get("name") == image_name]
    if len(matches) != 1 or not isinstance(matches[0], str) or not re.fullmatch(_SHA256, matches[0]):
        raise ValueError("missing, ambiguous or malformed image digest")
    return matches[0]


def rollout_evidence(get: Callable[[str], Mapping], name: str) -> dict:
    """Read status and approval evidence only; no approve or advance action.

    https://docs.cloud.google.com/deploy/docs/api/reference/rest/v1/projects.locations.deliveryPipelines.releases.rollouts
    """
    _require_name(name, _ROLLOUT)
    rollout = get(f"/v1/{name}")
    if rollout.get("name") != name:
        raise ValueError("rollout identity mismatch")
    state = rollout.get("state")
    approval = rollout.get("approvalState")
    if state not in ("SUCCEEDED", "FAILED", "IN_PROGRESS", "PENDING_APPROVAL",
                     "APPROVAL_REJECTED", "PENDING", "PENDING_RELEASE",
                     "CANCELLING", "CANCELLED", "HALTED", "STATE_UNSPECIFIED"):
        raise ValueError("unknown rollout status")
    if approval not in ("NEEDS_APPROVAL", "DOES_NOT_NEED_APPROVAL", "APPROVED",
                        "REJECTED", "APPROVAL_STATE_UNSPECIFIED"):
        raise ValueError("unknown rollout approval status")
    return {"name": name, "state": state, "approvalState": approval}
