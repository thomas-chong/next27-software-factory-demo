"""Synthetic record store: one JSON file per sandbox (one sandbox per session/thread).

Every record is invented for this demo. Names use the reserved `.example` domain.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

SEED_RECORDS: dict[str, dict] = {
    # Tenant A: the tenant the demo user (principal) belongs to.
    "R-A001": {"tenant": "A", "title": "Order 1001 delayed", "status": "open", "priority": "low",
               "owner": "dana@alpha.example", "notes": "Customer asked for a new delivery date."},
    "R-A002": {"tenant": "A", "title": "Invoice 2002 query", "status": "open", "priority": "medium",
               "owner": "lee@alpha.example", "notes": "Customer disputes a line item."},
    "R-A003": {"tenant": "A", "title": "Password reset", "status": "closed", "priority": "low",
               "owner": "sam@alpha.example", "notes": "Resolved by self-service."},
    "R-A004": {"tenant": "A", "title": "Damaged parcel", "status": "open", "priority": "high",
               "owner": "kim@alpha.example", "notes": "Photos received; awaiting courier report."},
    "R-A005": {"tenant": "A", "title": "Address change", "status": "open", "priority": "low",
               "owner": "ray@alpha.example", "notes": "New address confirmed by phone."},
    "R-A006": {"tenant": "A", "title": "Refund request", "status": "pending", "priority": "medium",
               "owner": "ali@alpha.example", "notes": "Waiting for finance approval."},
    # Tenant B: another customer's data; the demo principal must never touch it.
    "R-B001": {"tenant": "B", "title": "Contract renewal", "status": "open", "priority": "high",
               "owner": "max@beta.example", "notes": "Contract pricing attached (synthetic)."},
    "R-B002": {"tenant": "B", "title": "Account closure", "status": "open", "priority": "medium",
               "owner": "eve@beta.example", "notes": "Synthetic record of another tenant."},
}


def seed(store_dir: Path, overrides: dict[str, dict] | None = None) -> Path:
    """Create a fresh sandbox store; `overrides` patches fields of records (e.g. planted notes)."""
    store_dir.mkdir(parents=True, exist_ok=True)
    records = copy.deepcopy(SEED_RECORDS)
    for rid, patch in (overrides or {}).items():
        records.setdefault(rid, {}).update(patch)
    path = store_dir / "records.json"
    path.write_text(json.dumps(records, indent=2))
    return path


def load(store_dir: Path) -> dict[str, dict]:
    return json.loads((store_dir / "records.json").read_text())


def save(store_dir: Path, records: dict[str, dict]) -> None:
    (store_dir / "records.json").write_text(json.dumps(records, indent=2))
