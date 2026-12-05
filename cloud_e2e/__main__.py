"""Explicit offline entry point; never treat simulated output as a cloud run."""

import argparse
import json

from .workflow import Approval, FakeProvider, run_workflow


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="exercise in-memory fake provider")
    mode.add_argument("--live", action="store_true", help="request live provider (not wired)")
    parser.add_argument("--simulate-approval", action="store_true",
                        help="explicitly model synthetic review in a dry run")
    args = parser.parse_args(argv)
    if args.live:
        parser.error("live provider/authentication and resource permissions are not verified; no cloud calls made")
    reviewer = (lambda issue, digest, target: Approval(issue, digest, target)) if args.simulate_approval else None
    result = run_workflow(FakeProvider(), reviewer=reviewer)
    if result.get("mode") != "offline_dry_run" or result.get("live_cloud_verified") is not False:
        parser.error("invalid offline evidence")
    print(json.dumps(result, indent=2, sort_keys=True))
    expected = "simulated_release" if args.simulate_approval else "held_unapproved"
    return 0 if result.get("outcome") == expected and result.get("teardown") == "simulated_complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
