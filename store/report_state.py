"""Report lifecycle state and send log: draft → pending_review → approved | denied → sent."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.settings import DATA_STORE_DIR

_REPORT_STATE_FILE = DATA_STORE_DIR / "report_state.json"
_SEND_LOG_FILE = DATA_STORE_DIR / "send_log.json"

VALID_STATUSES = ("draft", "pending_review", "approved", "denied", "sent")


def _load_state() -> List[Dict[str, Any]]:
    if not _REPORT_STATE_FILE.exists():
        return []
    try:
        with open(_REPORT_STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_state(records: List[Dict[str, Any]]) -> None:
    _REPORT_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(_REPORT_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def _key(brand_id: str, quarter: str) -> tuple:
    return (str(brand_id).strip(), str(quarter).strip())


def get_report(brand_id: str, quarter: str) -> Optional[Dict[str, Any]]:
    """Get the latest report record for this brand_id and quarter."""
    records = _load_state()
    for r in reversed(records):
        if (r.get("brand_id"), r.get("quarter")) == _key(brand_id, quarter):
            return r
    return None


def set_report(
    brand_id: str,
    quarter: str,
    status: str,
    deck_path: Optional[str] = None,
) -> None:
    """Create or update report state. status one of: draft, pending_review, approved, denied, sent."""
    if status not in VALID_STATUSES:
        status = "pending_review"
    key = _key(brand_id, quarter)
    now = datetime.now(timezone.utc).isoformat()
    records = _load_state()
    # Update existing or append
    found = False
    for r in records:
        if (r.get("brand_id"), r.get("quarter")) == key:
            r["status"] = status
            r["updated_at"] = now
            if deck_path is not None:
                r["deck_path"] = deck_path
            if status == "approved":
                r["approved_at"] = now
            if status == "sent":
                r["sent_at"] = now
            found = True
            break
    if not found:
        records.append({
            "brand_id": key[0],
            "quarter": key[1],
            "status": status,
            "deck_path": deck_path or "",
            "created_at": now,
            "updated_at": now,
            "approved_at": None,
            "sent_at": None,
        })
    _save_state(records)


def list_reports() -> List[Dict[str, Any]]:
    """List all report records (latest per brand/quarter)."""
    records = _load_state()
    seen = {}
    for r in reversed(records):
        k = (r.get("brand_id"), r.get("quarter"))
        if k not in seen:
            seen[k] = r
    return list(seen.values())


def append_send_log(brand_id: str, quarter: str, recipient: Optional[str] = None) -> None:
    """Append an entry to the send log (audit trail for 'sent to client')."""
    _SEND_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    entries = []
    if _SEND_LOG_FILE.exists():
        try:
            with open(_SEND_LOG_FILE, "r", encoding="utf-8") as f:
                entries = json.load(f)
        except Exception:
            entries = []
    entries.append({
        "brand_id": str(brand_id),
        "quarter": str(quarter),
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "recipient": recipient or None,
    })
    with open(_SEND_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
