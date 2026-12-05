"""Offline validation of typed, synthetic-workload evidence exports only.

Never use this module on raw provider logs, traces, credentials or screenshots.
An accepted export is an operator assertion, not proof of a cloud run.
"""

import argparse
import json
from pathlib import Path
import sys

MAX_BYTES = 256 * 1024
MAX_EVENTS = 1000
MODES = ("local_mock", "cloud_measured")
SOURCES = ("synthetic_trace", "synthetic_log")
STAGES = ("proposal", "check", "review", "approval", "release", "cleanup")
STATUSES = ("passed", "failed", "denied", "held", "completed")


class EvidenceError(ValueError):
    """Rejected input; messages never include input content."""


def require(condition: bool) -> None:
    if not condition:
        raise EvidenceError("Invalid evidence export; no output emitted.")


def exact_fields(value: object, fields: set[str]) -> None:
    require(type(value) is dict and value.keys() == fields)


def integer(value: object, minimum: int, maximum: int) -> None:
    require(type(value) is int and minimum <= value <= maximum)


def sanitize(export: dict) -> dict:
    """Validate and project a version-1 export into a public-field-only record.

    Slot numbers are assigned by the exporter, never derived here from private IDs.
    They correlate within one export, not across environments.
    """
    exact_fields(export, {"version", "mode", "synthetic_workload", "run_slot", "events"})
    integer(export["version"], 1, 1)
    require(export["mode"] in MODES and export["synthetic_workload"] is True)
    integer(export["run_slot"], 1, 999)
    events = export["events"]
    require(type(events) is list and 1 <= len(events) <= MAX_EVENTS)
    public_events = []
    for index, event in enumerate(events, 1):
        exact_fields(event, {"sequence", "source", "stage", "status", "subject_slot", "count"})
        integer(event["sequence"], index, index)
        require(event["source"] in SOURCES and event["stage"] in STAGES and event["status"] in STATUSES)
        integer(event["subject_slot"], 1, 999)
        integer(event["count"], 0, 1000000)
        public_events.append({
            "sequence": index,
            "source": event["source"],
            "stage": event["stage"],
            "status": event["status"],
            "subject": f"subject-{event['subject_slot']:03d}",
            "count": event["count"],
        })
    return {
        "version": 1,
        "mode": export["mode"],
        "synthetic_workload": True,
        "provenance": "operator_asserted_not_verified",
        "run": f"run-{export['run_slot']:03d}",
        "events": public_events,
    }


def unique_object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def read_export(path: Path) -> dict:
    """Read a bounded, prepared local JSON export, without echoing parse errors."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES)
        return sanitize(json.loads(raw, object_pairs_hook=unique_object))
    except (OSError, ValueError, RecursionError):
        raise EvidenceError("Invalid or unreadable evidence export; no output emitted.") from None


def recording_manifest(public: dict) -> dict:
    """Make captions from validated evidence; never record or execute anything."""
    label = ("LOCAL MOCK — NOT CLOUD EVIDENCE" if public["mode"] == "local_mock"
             else "CLOUD MEASURED — OPERATOR ASSERTED; NOT INDEPENDENTLY VERIFIED")
    return {
        "kind": "recording_dry_run",
        "mode": public["mode"],
        "run": public["run"],
        "watermark": label,
        "captions": [
            f"{event['sequence']}. {event['stage']}: {event['status']} (count={event['count']})"
            for event in public["events"]
        ],
        "recording_created": False,
        "publication_authorized": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sanitize", "recording-plan"))
    parser.add_argument("export", type=Path, help="prepared synthetic-workload JSON export")
    args = parser.parse_args()
    try:
        public = read_export(args.export)
    except EvidenceError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(public if args.action == "sanitize" else recording_manifest(public), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
