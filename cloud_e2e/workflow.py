"""Offline lifecycle rehearsal for an inert banner fixture; no cloud adapter."""

from dataclasses import dataclass
from typing import Callable, Protocol
from uuid import uuid4

from blueprint_rehearsal import (
    AFTER, BEFORE, RELEASE_TARGET, TARGET, Candidate, Check, check,
)

MODE = "offline_dry_run"
ISSUE_ID = "synthetic-banner-001"
TTL_SECONDS = 300


@dataclass(frozen=True)
class IssueEvent:
    issue_id: str = ISSUE_ID
    target: str = TARGET


@dataclass(frozen=True)
class Approval:
    issue_id: str
    digest: str
    target: str


@dataclass(frozen=True)
class Scope:
    issue_id: str
    ttl_seconds: int
    run_id: str


class Provider(Protocol):
    """Trusted, offline-only injection boundary. Operations model no external writes."""

    def provision(self, scope: Scope) -> None: ...
    def sandbox(self, scope: Scope) -> None: ...
    def propose(self, scope: Scope, attempt: int, feedback: tuple[str, ...]) -> Candidate: ...
    def independent_check(self, scope: Scope, candidate: Candidate) -> Check: ...
    def mock_release(self, scope: Scope, digest: str, target: str) -> None: ...
    def teardown(self, scope: Scope) -> None: ...


Reviewer = Callable[[str, str, str], Approval | None]


def run_workflow(provider: Provider, issue: IssueEvent = IssueEvent(), *,
                 reviewer: Reviewer | None = None,
                 release_target: str = RELEASE_TARGET) -> dict:
    """Model five stages; reject unrecognized inputs before provisioning.

    The provider must scope teardown to this invocation, including partially
    provisioned resources. The approval callback is a trusted external input;
    this local simulation does not authenticate a real reviewer.
    """
    trace: list[dict] = []
    attempts = 0
    releases = 0
    digest = None
    outcome = "rejected_scope"
    teardown = "not_required"

    def emit(stage: int, event: str, **details: object) -> None:
        trace.append(dict(mode=MODE, sequence=len(trace) + 1, stage=stage,
                          event=event, **details))

    def finish() -> dict:
        emit(5, "metadata_evidence", outcome=outcome, attempts=attempts,
             digest=digest, simulated_release_count=releases, teardown=teardown)
        return dict(mode=MODE, live_cloud_verified=False, outcome=outcome,
                    attempts=attempts, simulated_release_count=releases,
                    digest=digest, teardown=teardown, trace=trace)

    emit(1, "plan", fixture=ISSUE_ID, target=TARGET, ttl_seconds=TTL_SECONDS)
    if issue != IssueEvent() or release_target != RELEASE_TARGET:
        emit(1, "scope_denied")
        return finish()
    emit(1, "synthetic_issue", issue_id=ISSUE_ID)
    scope = Scope(ISSUE_ID, TTL_SECONDS, uuid4().hex)

    def execute() -> str:
        nonlocal attempts, releases, digest
        provider.provision(scope)
        emit(2, "coordinator_simulated")
        provider.sandbox(scope)
        emit(2, "sandbox_simulated", ttl_seconds=scope.ttl_seconds)
        feedback: tuple[str, ...] = ()
        for attempts in (1, 2):
            candidate = provider.propose(scope, attempts, feedback)
            if type(candidate) is not Candidate or candidate.target != TARGET or candidate.before != BEFORE:
                emit(3, "candidate_scope_denied")
                return "rejected_scope"
            # Only the two known inert fixture values are accepted, never arbitrary code.
            if candidate.after not in ("Ready", AFTER):
                emit(3, "candidate_value_denied")
                return "rejected_scope"
            expected = check(candidate)
            observed = provider.independent_check(scope, candidate)
            if observed != expected:
                emit(3, "checker_mismatch")
                return "rejected_check"
            feedback = expected.failures
            emit(3, "independent_check", attempt=attempts, passed=not feedback,
                 failures=list(feedback))
            if not feedback:
                digest = candidate.digest
                break
            if attempts == 1:
                emit(3, "one_repair_requested")
        else:
            return "check_failed"
        if digest is None:
            return "rejected_check"
        emit(4, "release_hold", digest=digest, target=RELEASE_TARGET)
        approval = reviewer(ISSUE_ID, digest, RELEASE_TARGET) if reviewer else None
        if approval is None:
            return "held_unapproved"
        if type(approval) is not Approval or approval != Approval(ISSUE_ID, digest, RELEASE_TARGET):
            emit(4, "approval_binding_denied")
            return "rejected_approval"
        emit(4, "external_approval_simulated", digest=digest, target=RELEASE_TARGET)
        provider.mock_release(scope, digest, RELEASE_TARGET)
        releases += 1
        emit(4, "release_simulated", digest=digest, target=RELEASE_TARGET)
        return "simulated_release"

    try:
        outcome = execute()
    except Exception:
        # Do not expose arbitrary provider exception text in metadata.
        outcome = "provider_error"
        emit(5, "workflow_error")
    finally:
        try:
            provider.teardown(scope)
            teardown = "simulated_complete"
            emit(5, "teardown_simulated", issue_id=scope.issue_id)
        except Exception:
            teardown = "failed"
            outcome = "teardown_error"
            emit(5, "teardown_failed")
    return finish()


def dry_run() -> dict:
    """Public-safe offline rehearsal, without any reviewer approval or live mode."""
    return run_workflow(FakeProvider())


class FakeProvider:
    """In-memory call ledger; no credentials, files, commands or network."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def provision(self, scope: Scope) -> None:
        self.calls.append(("provision", scope))

    def sandbox(self, scope: Scope) -> None:
        self.calls.append(("sandbox", scope))

    def propose(self, scope: Scope, attempt: int, feedback: tuple[str, ...]) -> Candidate:
        self.calls.append(("propose", scope, attempt, feedback))
        return Candidate(TARGET, BEFORE, "Ready" if attempt == 1 else AFTER)

    def independent_check(self, scope: Scope, candidate: Candidate) -> Check:
        self.calls.append(("independent_check", scope, candidate.digest))
        return check(candidate)

    def mock_release(self, scope: Scope, digest: str, target: str) -> None:
        self.calls.append(("mock_release", scope, digest, target))

    def teardown(self, scope: Scope) -> None:
        self.calls.append(("teardown", scope))
