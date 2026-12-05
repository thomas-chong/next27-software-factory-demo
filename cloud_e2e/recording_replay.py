"""Make an asciinema-format *editorial replay*, not a capture of a cloud run.

Input is the prepared allowlisted evidence format, never raw traces or credentials.
The synthetic playback cadence is not an observed latency or timeline.
"""
import argparse
import json
from pathlib import Path
import sys

from .evidence import EvidenceError, read_export, recording_manifest


def srt_time(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, sec = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{sec:02d},000"


def replay_files(public: dict) -> tuple[str, str]:
    plan = recording_manifest(public)
    # A fixed playback interval is editorial only, not execution-time evidence.
    interval = 4
    label = "EDITORIAL REPLAY — NOT AN ORIGINAL CLOUD RECORDING"
    events = [json.dumps({"version": 2, "width": 100, "height": 28}),
              json.dumps([0, "o", label + "\r\n" + plan["watermark"] + "\r\n"])]
    captions = []
    marker = ("LOCAL MOCK / EDITORIAL REPLAY" if plan["mode"] == "local_mock"
              else "OPERATOR-ASSERTED / EDITORIAL REPLAY")
    for i, caption in enumerate(plan["captions"], 1):
        start = (i - 1) * interval + 1
        events.append(json.dumps([start, "o", f"[{marker}] {caption}\r\n"]))
        captions.append(f"{i}\n{srt_time(start)} --> {srt_time(start + interval)}\n{marker}\n{caption}\n")
    # Keep the last line visible in players that use the final event timestamp.
    events.append(json.dumps([len(plan["captions"]) * interval + 1, "o", "End of editorial replay.\r\n"]))
    return "\n".join(events) + "\n", "\n".join(captions)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path, help="new directory for local replay files")
    args = parser.parse_args(argv)
    try:
        cast, captions = replay_files(read_export(args.export))
        args.output.mkdir(exist_ok=False)
        (args.output / "editorial-replay.cast").write_text(cast, encoding="utf-8")
        (args.output / "editorial-replay.srt").write_text(captions, encoding="utf-8")
    except (EvidenceError, OSError, ValueError):
        print("Replay unavailable; check the prepared export and use a new output directory.", file=sys.stderr)
        return 1
    print("Local editorial replay files written; no recording or publication performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
