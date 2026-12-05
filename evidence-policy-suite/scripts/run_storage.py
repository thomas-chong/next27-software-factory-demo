"""Local append-only storage for generated historical-suite artifacts."""

import json
from pathlib import Path
import tempfile


def new_run(runs: Path, prefix: str) -> Path:
    runs.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=runs))


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=1)
