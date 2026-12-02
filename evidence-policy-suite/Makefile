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

test: setup bench         # unit tests + 36 live scenarios on Gemini + metrics
	uv run pytest tests -q 2>&1 | tee results/raw/pytest_output.txt
	uv run python scripts/report.py

report:
	uv run python scripts/report.py

all: spike test demo

record: setup
	./scripts/record.sh

clean-runs:               # removes per-run sandboxes and audit logs (spend.jsonl is kept)
	rm -rf results/runs
