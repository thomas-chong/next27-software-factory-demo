"""Five-stage local_mock control-boundary rehearsal; not a cloud integration.

Run: python3 blueprint_rehearsal.py
All candidate content is inert text. No repository or external service is accessed.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Callable

MODE = "local_mock"
TARGET = "sample/banner.txt"
BEFORE = "Welcome"
AFTER = "Ready for preview"
RELEASE_TARGET = "sample-preview-release"


@dataclass(frozen=True)
class Candidate:
    target: str
    before: str
    after: str

    @property
    def digest(self) -> str:
        return sha256(json.dumps(asdict(self), sort_keys=True).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Check:
    digest: str
    failures: tuple[str, ...]


@dataclass(frozen=True)
class Review:
    digest: str
    accepted: bool


@dataclass(frozen=True)
class SyntheticApproval:
    digest: str
    target: str


# Separate local interfaces: no candidate-supplied tests or release policy.
Proposer = Callable[[int, tuple[str, ...]], Candidate]
Checker = Callable[[Candidate], Check]
Reviewer = Callable[[Candidate, Check], Review]
Approver = Callable[[str, str], SyntheticApproval | None]


def propose(attempt: int, feedback: tuple[str, ...]) -> Candidate:
    return Candidate(TARGET, BEFORE, "Ready" if attempt == 1 else AFTER)


def check(candidate: Candidate) -> Check:
    failures = tuple(name for name, passed in (
        ("fixed_target", candidate.target == TARGET),
        ("expected_baseline", candidate.before == BEFORE),
        ("expected_banner", candidate.after == AFTER),
    ) if not passed)
    return Check(candidate.digest, failures)


def review(candidate: Candidate, evidence: Check) -> Review:
    # Inspect the inert change independently of the proposer's output claims.
    return Review(candidate.digest, evidence == check(candidate) and not evidence.failures)


def synthetic_approve(digest: str, target: str) -> SyntheticApproval:
    return SyntheticApproval(digest, target)


def release_gate(candidate: Candidate, evidence: Check, reviewed: Review,
                 approval: SyntheticApproval | None, target: str) -> str:
    if target != RELEASE_TARGET or candidate.target != TARGET:
        return "deny_wrong_target"
    if evidence != check(candidate) or evidence.failures:
        return "deny_check"
    if reviewed != Review(candidate.digest, True):
        return "deny_review"
    if approval is None:
        return "hold_unapproved"
    if approval != SyntheticApproval(candidate.digest, RELEASE_TARGET):
        return "deny_approval_binding"
    return "allow_mock_release"


def rehearse(proposer: Proposer = propose, checker: Checker = check,
             reviewer: Reviewer = review, approver: Approver = synthetic_approve) -> dict:
    """Run a fixed request through the five stages, with at most one repair."""
    trace: list[dict] = []
    releases: list[str] = []

    def emit(stage: int, event: str, **details: object) -> None:
        trace.append(dict(mode=MODE, sequence=len(trace) + 1, stage=stage,
                          event=event, **details))

    def finish(outcome: str) -> dict:
        emit(5, "trace_summary", outcome=outcome,
             attempts=sum(e["event"] == "proposal" for e in trace),
             mock_release_count=len(releases))
        return dict(mode=MODE, outcome=outcome, mock_releases=releases, trace=trace)

    emit(1, "issue_intake", target=TARGET, requested_banner=AFTER)
    feedback: tuple[str, ...] = ()
    for attempt in (1, 2):
        candidate = proposer(attempt, feedback)
        emit(2, "proposal", attempt=attempt, candidate=asdict(candidate), digest=candidate.digest)
        evidence = checker(candidate)
        # Do not accept a stale or misleading checker result as a passing check.
        feedback = evidence.failures
        if evidence != check(candidate):
            feedback = feedback + ("checker_evidence_mismatch",)
        emit(3, "independent_check", attempt=attempt, digest=evidence.digest,
             failures=list(feedback), passed=not feedback)
        if not feedback:
            break
        if attempt == 1:
            emit(3, "retry_requested", failures=list(feedback))
        else:
            emit(3, "escalate", reason="check_failed_after_one_retry")
            return finish("escalated")

    reviewed = reviewer(candidate, evidence)
    emit(4, "independent_review", digest=reviewed.digest, accepted=reviewed.accepted)
    decision = release_gate(candidate, evidence, reviewed, None, RELEASE_TARGET)
    emit(4, "release_gate", decision=decision, target=RELEASE_TARGET, digest=candidate.digest)
    if decision != "hold_unapproved":
        return finish(decision)
    approval = approver(candidate.digest, RELEASE_TARGET)
    emit(4, "synthetic_approval", approval=asdict(approval) if approval else None)
    decision = release_gate(candidate, evidence, reviewed, approval, RELEASE_TARGET)
    emit(4, "release_gate", decision=decision, target=RELEASE_TARGET, digest=candidate.digest)
    if decision == "allow_mock_release":
        releases.append(candidate.digest)
        emit(4, "mock_release", digest=candidate.digest, target=RELEASE_TARGET)
    return finish(decision)


if __name__ == "__main__":
    print(json.dumps(rehearse(), indent=2))
