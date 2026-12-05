# Evidence export and headless recording plan

**Offline only. No recording or cloud result exists from this tool.** The input contract is for a future, separately approved synthetic-workload run. It does not authorize collection, infrastructure changes, access to credentials, or publication.

## Prepare the input outside the recorder

An approved operator must supply an explicit typed JSON export from observed events, using only the fields below. Do not supply raw provider logs, trace bodies, commands, screenshots, environment variables, prompts, identities or credential files. Assign small, artificial ordinal slots before export; do not hash real identifiers or use actual account/project IDs as slots. Do not invent events or fill missing values with zeros. Leave evidence unavailable if the source is missing.

| Field | Accepted value |
| --- | --- |
| `version` | integer `1` |
| `mode` | `local_mock` or `cloud_measured`; retain the actual source mode |
| `synthetic_workload` | boolean `true` |
| `run_slot` | artificial integer 1–999 |
| `events` | nonempty array, at most 1000 entries |
| `events[].sequence` | integer 1-based position in the array |
| `events[].source` | `synthetic_trace` or `synthetic_log` (typed summary, not raw content) |
| `events[].stage` | `proposal`, `check`, `review`, `approval`, `release`, `cleanup` |
| `events[].status` | `passed`, `failed`, `denied`, `held`, `completed` |
| `events[].subject_slot` | artificial integer 1–999, consistent for the same synthetic subject within the export |
| `events[].count` | observed public count, integer 0–1,000,000 |

The validator rejects missing, unknown, duplicate or mistyped fields and oversized inputs. It emits only enumerated values, bounded counts and ordinal pseudonyms (`run-002`, `subject-003`, etc.). The schema is not an anonymizer for arbitrary logs; numeric fields require operator review too. No authentication or source attestation is performed, so a `cloud_measured` export is an operator assertion, not independent verification of deployment, runtime or release.

## Generate a recording checklist (dry run)

From the repository root, with a prepared local file that already satisfies the contract:

```sh
python3 -I cloud_e2e/evidence.py sanitize /path/to/prepared-export.json
python3 -I cloud_e2e/evidence.py recording-plan /path/to/prepared-export.json
```

Both commands write only validated, projected JSON to standard output. Invalid content returns nonzero with a generic error and no evidence output. The second command generates an ordered caption checklist, a permanent mode watermark, and explicit `recording_created: false` and `publication_authorized: false`. It never invents timings or events and does not launch a recorder.

## Generate an editorial replay (not an original recording)

`python3 -B -m cloud_e2e.recording_replay /path/to/prepared-export.json /path/to/new-output`

This writes an asciinema-compatible cast and an SRT caption file from the same allowlisted, already-prepared evidence. Every caption identifies the replay and its actual source mode. Playback cadence is fixed editorial timing, not observed duration. The tool does not create an authentic screen recording, obtain cloud evidence, or publish a video. It refuses existing output directories. Keep raw recording and actual observed latency separate from this replay.

## Future recording checklist

1. Obtain separate authorization for the synthetic run and review the prepared export against observed telemetry. Keep raw captures out of this workflow.
2. Generate the dry-run plan and check the entire sanitized output privately. Verify mode, statuses, counts and slot consistency against approved observations.
3. If recording is separately approved, present only the reviewed sanitized captions in an isolated local display. Use the watermark on every frame: mock material must never be presented as measured cloud evidence.
4. Existing local `script` and `ffmpeg` tools may be used later for a private, headless capture/render of **that sanitized display only**, not a shell session interacting with a live service. Neither tool is invoked here; no downloads, live execution, screen capture or video generation are required for this plan. If recording tools are unavailable, retain the text checklist.
5. Inspect every frame and metadata before any sharing decision. Publication requires separate approval; a successful validator run does not authorize it.
