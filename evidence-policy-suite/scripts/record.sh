#!/usr/bin/env bash
# Records the automated demo as an asciinema cast (asciinema via uvx); falls back to `script`.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p results/recording
CMD="uv run python scripts/demo.py --pause 1.5"
if uvx asciinema --version >/dev/null 2>&1; then
  uvx asciinema rec --overwrite -q -i 2 -t "agent-action-policy demo" -c "$CMD" results/recording/demo.cast
else
  script -q -T results/recording/demo.timing -c "$CMD" results/recording/demo.typescript
fi
uvx asciinema cat results/recording/demo.cast 2>/dev/null | sed "s/\x1b\[[0-9;]*m//g" > results/recording/demo.txt || true
