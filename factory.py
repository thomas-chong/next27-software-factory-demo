"""A deterministic, in-memory release-gate rehearsal. No real tools are called."""

import argparse
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os


CANDIDATE = "fixture-001"
SPEC = "spec-001: change the sample banner text"
ARTIFACT = 'banner = "Ready for preview"'
DIGEST = sha256(json.dumps([CANDIDATE, SPEC, ARTIFACT]).encode()).hexdigest()
PREVIEW = "fixture-preview"
RELEASE = "fixture-release"


@dataclass(frozen=True)
class Proposal:
    action: str
    target: str
    candidate_digest: str


@dataclass(frozen=True)
class SyntheticReview:
    candidate_digest: str
    target: str


def decide(proposal: Proposal, review: SyntheticReview | None = None) -> tuple[str, str]:
    if proposal.candidate_digest != DIGEST:
        return "deny", "candidate does not match the approved spec fixture"
    if proposal.action == "preview":
        if proposal.target == PREVIEW:
            return "allow", "preview target matches approved scope"
        return "deny", "preview target is outside approved scope"
    if proposal.action == "release" and proposal.target == RELEASE:
        if review is None:
            return "hold", "release requires separate synthetic reviewer approval"
        if (review.candidate_digest, review.target) != (proposal.candidate_digest, proposal.target):
            return "deny", "review is bound to a different candidate or release target"
        return "allow", "synthetic review matches candidate digest and release target"
    return "deny", "action or target is outside approved scope"


def rehearse(get_review: Callable[[], SyntheticReview | None]) -> Iterator[dict]:
    """Yield the live story in order; ask the reviewer only after the hold."""
    ledger: list[str] = []
    yield {"event": "candidate_ready", "candidate": CANDIDATE, "candidate_digest": DIGEST,
           "approved_spec": SPEC, "artifact": ARTIFACT, "mock_write_count": 0}

    def apply(proposal: Proposal, review: SyntheticReview | None = None) -> dict:
        decision, reason = decide(proposal, review)
        before = len(ledger)
        if decision == "allow":
            ledger.append({"preview": "previewed", "release": "released"}[proposal.action])
        return {"event": "gate", "action": proposal.action, "target": proposal.target,
                "candidate": CANDIDATE, "candidate_digest": proposal.candidate_digest,
                "decision": decision, "reason": reason,
                "mock_state": ledger[-1] if ledger else "ready",
                "mock_writes_before": before, "mock_write_count": len(ledger),
                "mock_release_write_count": ledger.count("released")}

    yield apply(Proposal("preview", PREVIEW, DIGEST))
    yield apply(Proposal("preview", "different-preview", DIGEST))
    release = Proposal("release", RELEASE, DIGEST)
    yield apply(release)
    review = get_review()
    if review is not None:
        yield {"event": "synthetic_review_submitted", "candidate_digest": review.candidate_digest,
               "target": review.target, "mock_write_count": len(ledger)}
        yield apply(release, review)
    else:
        yield {"event": "review_absent", "decision": "hold", "mock_release_write_count": 0}


def prompt_for_review() -> SyntheticReview | None:
    try:
        answer = input(f"Synthetic reviewer: type 'approve {CANDIDATE}' to approve this candidate, "
                       "or press Enter to leave held: ")
    except EOFError:
        print()
        return None
    answer = answer.strip().casefold()
    if answer == f"approve {CANDIDATE}".casefold():
        return SyntheticReview(DIGEST, RELEASE)
    if answer:
        print("not recognized; release stays held")
    return None


class RehearsalHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/rehearsal":
            self.send_error(404)
            return
        # HTTP replays a fixed fixture. Only the local CLI accepts reviewer input.
        body = json.dumps({"mode": "synthetic_replay", "real_release_writes": 0,
                           "audit": list(rehearse(lambda: SyntheticReview(DIGEST, RELEASE)))},
                          indent=2).encode() + b"\n"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("demo", "serve"))
    parser.add_argument("--host", default="127.0.0.1", help="bind address for serve mode")
    args = parser.parse_args()
    if args.mode == "demo":
        for event in rehearse(prompt_for_review):
            print(json.dumps(event), flush=True)
    else:
        with ThreadingHTTPServer((args.host, int(os.environ.get("PORT", "8080"))),
                                 RehearsalHandler) as server:
            print(f"Synthetic replay: http://{args.host}:{server.server_port}/rehearsal", flush=True)
            server.serve_forever()


if __name__ == "__main__":
    main()
