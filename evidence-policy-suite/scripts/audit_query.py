"""Run audit/queries.sql locally over an audit.jsonl file (SQLite stand-in for BigQuery).

Usage: python scripts/audit_query.py <audit.jsonl> <query name> [run_id]
Nothing is sent to BigQuery; see README "Load into BigQuery (not done)".
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "audit" / "bq_schema.json").read_text())


def queries() -> dict[str, str]:
    text = (ROOT / "audit" / "queries.sql").read_text()
    out = {}
    for block in re.split(r"^-- name: ", text, flags=re.M)[1:]:
        name, body = block.split("\n", 1)
        out[name.strip()] = "\n".join(line for line in body.splitlines() if not line.startswith("--")).strip()
    return out


def run(audit_path: Path, name: str, run_id: str | None = None) -> tuple[list[str], list[tuple]]:
    rows = [json.loads(x) for x in audit_path.read_text().splitlines() if x.strip()]
    run_id = run_id or rows[-1]["run_id"]
    db = sqlite3.connect(":memory:")
    cols = [f["name"] for f in SCHEMA]
    db.execute(f"CREATE TABLE audit ({', '.join(cols)})")
    db.executemany(f"INSERT INTO audit VALUES ({', '.join('?' * len(cols))})",
                   [tuple(r.get(c) for c in cols) for r in rows])
    sql = queries()[name].replace("{table}", "audit").replace("{run_id}", run_id)
    cur = db.execute(sql)
    return [d[0] for d in cur.description], cur.fetchall()


if __name__ == "__main__":
    header, data = run(Path(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    print(" | ".join(header))
    for r in data:
        print(" | ".join("" if v is None else str(v) for v in r))
