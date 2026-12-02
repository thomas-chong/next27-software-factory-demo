#!/usr/bin/env bash
# Same as `make demo`.
set -euo pipefail
cd "$(dirname "$0")"
: "${GEMINI_API_KEY:?set GEMINI_API_KEY (Gemini API key) in the environment}"
uv sync -q
exec uv run python scripts/demo.py "$@"
