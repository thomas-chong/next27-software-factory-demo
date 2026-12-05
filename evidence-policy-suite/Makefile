# One command: `make demo`. Needs uv and GEMINI_API_KEY in the environment.
.PHONY: setup demo demo-live unit test bench report spike all record clean-runs

setup:
	uv sync

demo: setup
	uv run python scripts/demo.py

demo-live: setup          # on stage: you click approve/reject
	uv run python scripts/demo.py --interactive --pause 2

spike: setup
	uv run python scripts/spike.py

unit: setup               # deterministic, no model calls
	uv run pytest tests/test_policy.py -q

bench: setup
	uv run python scripts/bench_policy.py

test: setup               # unit tests + live scenarios on Gemini; per-run metrics
	uv run pytest tests -q -s

report:                   # make report RUN=<run-id> for a new suite run
	uv run python scripts/report.py "$(RUN)"

all: spike test demo

record: setup
	./scripts/record.sh

clean-runs:               # historical run artifacts are committed; do not delete them
	@printf '%s\n' 'Run artifacts are retained; remove individual uncommitted runs manually if needed.'
