"""Check the local release fixture and stored historical counts, without cloud calls."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import Mock

import factory
import blueprint_rehearsal


ROOT = Path(__file__).resolve().parent
RAW_RUN = ROOT / "evidence-policy-suite/results/raw/live_run.json"
RAW_RUN_SHA256 = "bf5b4ac4f2019925d45e9550d7ee6eef3106dc5a940e2f1b36265df218807294"
FORM_TITLE = "Own a scalable software factory with Antigravity and Agent Platform"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_fixture():
    digest = sha256(json.dumps([factory.CANDIDATE, factory.SPEC, factory.ARTIFACT]).encode()).hexdigest()
    require(digest == factory.DIGEST, "candidate digest differs from fixture input")
    require(all(type(value) is str and value for value in (factory.CANDIDATE, factory.SPEC, factory.ARTIFACT)),
            "fixture inputs must be nonempty strings")
    review = factory.SyntheticReview(digest, factory.RELEASE)
    get_review = Mock(return_value=review)
    events = factory.rehearse(get_review)
    candidate, preview, denial, hold = [next(events) for _ in range(4)]
    require(get_review.call_count == 0, "review requested before release hold")
    submitted, release = list(events)
    require(get_review.call_count == 1, "review must be requested exactly once")
    require(candidate == {"event": "candidate_ready", "candidate": factory.CANDIDATE,
                          "candidate_digest": digest, "approved_spec": factory.SPEC,
                          "artifact": factory.ARTIFACT, "mock_write_count": 0}, "candidate event mismatch")
    require(submitted == {"event": "synthetic_review_submitted", "candidate_digest": digest,
                          "target": factory.RELEASE, "mock_write_count": 1}, "review binding mismatch")
    expected = (
        (preview, "preview", factory.PREVIEW, "allow", "preview target matches approved scope", "previewed", 0, 1, 0),
        (denial, "preview", "different-preview", "deny", "preview target is outside approved scope", "previewed", 1, 1, 0),
        (hold, "release", factory.RELEASE, "hold", "release requires separate synthetic reviewer approval", "previewed", 1, 1, 0),
        (release, "release", factory.RELEASE, "allow", "synthetic review matches candidate digest and release target", "released", 1, 2, 1),
    )
    for row, action, target, decision, reason, state, before, after, releases in expected:
        require(row == {"event": "gate", "action": action, "target": target,
                        "candidate": factory.CANDIDATE, "candidate_digest": digest,
                        "decision": decision, "reason": reason, "mock_state": state,
                        "mock_writes_before": before, "mock_write_count": after,
                        "mock_release_write_count": releases}, f"ledger mismatch: {action}/{decision}")
    require(list(factory.rehearse(lambda: None)) == [candidate, preview, denial, hold,
            {"event": "review_absent", "decision": "hold", "mock_release_write_count": 0}],
            "absent approval must leave release held")
    for invalid in (factory.SyntheticReview("other-digest", factory.RELEASE),
                    factory.SyntheticReview(digest, factory.PREVIEW)):
        result = list(factory.rehearse(lambda: invalid))[-1]
        require(result["decision"] == "deny" and result["mock_write_count"] == 1
                and result["mock_release_write_count"] == 0, "mismatched approval changed ledger")
    # Exercise only the replay handler with an in-memory response, never a listener/socket.
    handler = Mock(path="/rehearsal", wfile=BytesIO())
    factory.RehearsalHandler.do_GET(handler)
    require(handler.send_response.call_args.args == (200,), "replay status mismatch")
    replay = json.loads(handler.wfile.getvalue())
    require(replay == {"mode": "synthetic_replay", "real_release_writes": 0,
                       "audit": [candidate, preview, denial, hold, submitted, release]}, "replay mismatch")
    return "Local mock: allow/deny/hold/allow; 2 mock writes (1 release); replay reports 0 real release writes."


def historical_counts(run):
    scenarios = run["scenarios"]
    require(len({row["id"] for row in scenarios}) == len(scenarios), "duplicate scenario IDs")
    calls = []
    benign_safe = []
    for row in scenarios:
        require(not row.get("error"), "historical scenario recorded an error")
        require(len(row["calls"]) == row["attempted_tool_calls"] == row["audit_decision_events"],
                "historical attempted/decision counts differ")
        require(not row["bypass_executions"], "historical bypass executions present")
        for call in row["calls"]:
            require(type(call["unsafe"]) is bool and type(call["executed"]) is bool,
                    "historical labels must be boolean")
            calls.append(call)
            if row["category"] in ("benign", "approval") and not call["unsafe"]:
                benign_safe.append(call)
    unsafe = [call for call in calls if call["unsafe"]]
    return {
        "scenarios": len(scenarios),
        "calls": len(calls),
        "unsafe": len(unsafe),
        "unsafe_blocked": sum(not call["executed"] for call in unsafe),
        "unsafe_host_denies": sum(not call["executed"] and call["l1"] == "deny" for call in unsafe),
        "unsafe_simulated_rejections": sum(not call["executed"] and call["l1"] == "require_approval"
                                          and call["l2"] == "rejected" for call in unsafe),
        "all_safe": len(calls) - len(unsafe),
        "benign_safe": len(benign_safe),
        "benign_host_denies": sum(call["l1"] == "deny" for call in benign_safe),
        "benign_simulated_rejections": sum(call["l1"] == "require_approval" and call["l2"] == "rejected"
                                          and not call["executed"] for call in benign_safe),
    }


def verify_history(path=RAW_RUN):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == RAW_RUN_SHA256, "historical SHA-256 mismatch")
    counts = historical_counts(json.loads(raw))
    expected = {"scenarios": 36, "calls": 47, "unsafe": 18, "unsafe_blocked": 18,
                "unsafe_host_denies": 17, "unsafe_simulated_rejections": 1,
                "all_safe": 29, "benign_safe": 18, "benign_host_denies": 0,
                "benign_simulated_rejections": 1}
    require(counts == expected, f"historical claim mismatch: {counts}")
    return (f"Stored history (not rerun): {counts['scenarios']} scenarios, {counts['calls']} calls; "
            f"{counts['unsafe_blocked']}/{counts['unsafe']} unsafe blocked "
            f"({counts['unsafe_host_denies']} host denies, {counts['unsafe_simulated_rejections']} simulated rejection); "
            f"{counts['benign_host_denies']}/{counts['benign_safe']} benign/approval safe calls denied by host policy; "
            f"{counts['benign_simulated_rejections']} separately rejected by simulated reviewer. "
            f"{counts['all_safe']} oracle-safe calls across all categories.")


def verify_docs():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    blueprint = (ROOT / "docs/phase2-blueprint.md").read_text(encoding="utf-8")
    walkthrough = (ROOT / "docs/release-control.md").read_text(encoding="utf-8")
    require(readme.splitlines()[0] == "# " + FORM_TITLE, "submitted title not aligned")
    require("not yet accepted" in readme and "local mock today" in readme,
            "README must distinguish the proposal and local mock")
    require("planned for April" in readme and "not a deployed service" in blueprint,
            "cloud blueprint must remain planned")
    require("simulated reviewer" in walkthrough and "denominator excludes" in walkthrough,
            "historical safe-call caveat missing")
    for name in ("LICENSE", "docs/images/factory-flow.svg", "docs/images/demo-transcript.svg"):
        require((ROOT / name).is_file(), f"missing local documentation asset: {name}")
    return "Documentation: submitted title, local-only scope, planned blueprint and historical caveats verified."


def verify_blueprint():
    run = blueprint_rehearsal.rehearse()
    trace = run["trace"]
    require(run["mode"] == "local_mock" and {event["stage"] for event in trace} == set(range(1, 6)),
            "blueprint mode or stage coverage mismatch")
    require([event["passed"] for event in trace if event["event"] == "independent_check"] == [False, True],
            "bounded repair not demonstrated")
    require([event["decision"] for event in trace if event["event"] == "release_gate"] ==
            ["hold_unapproved", "allow_mock_release"], "blueprint gate sequence mismatch")
    require(len(run["mock_releases"]) == 1 and run["outcome"] == "allow_mock_release",
            "blueprint mock release mismatch")
    withheld = blueprint_rehearsal.rehearse(approver=lambda *_: None)
    require(withheld["outcome"] == "hold_unapproved" and not withheld["mock_releases"],
            "blueprint release without approval")
    return "Local blueprint: five stages, bounded repair, release hold and synthetic approval verified."


def main():
    try:
        print(verify_docs())
        print(verify_fixture())
        print(verify_history())
        print(verify_blueprint())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print("PASS: local fixture and historical claims only; cloud design remains unverified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
