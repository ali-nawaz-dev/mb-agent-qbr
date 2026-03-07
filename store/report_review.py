"""Report review store: register, approve/deny, send; persistence under OUTPUTS_DIR."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.settings import OUTPUTS_DIR

_REVIEW_FILE = OUTPUTS_DIR / "report_review.json"
_SEND_LOG_FILE = OUTPUTS_DIR / "report_send_log.json"

VALID_STATUSES = ("pending_review", "approved", "denied", "sent")


def _load_reviews() -> List[Dict[str, Any]]:
    if not _REVIEW_FILE.exists():
        return []
    try:
        with open(_REVIEW_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_reviews(records: List[Dict[str, Any]]) -> None:
    _REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(_REVIEW_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def _load_send_log() -> List[Dict[str, Any]]:
    if not _SEND_LOG_FILE.exists():
        return []
    try:
        with open(_SEND_LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_send_log(entries: List[Dict[str, Any]]) -> None:
    _SEND_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(_SEND_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)


def register_report(brand_id: str, quarter: str, deck_path: str) -> tuple[str, str]:
    """Register a report for review. Returns (report_id, status='pending_review')."""
    report_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    records = _load_reviews()
    records.append({
        "report_id": report_id,
        "brand_id": str(brand_id).strip(),
        "quarter": str(quarter).strip(),
        "deck_path": str(deck_path),
        "status": "pending_review",
        "created_at": now,
        "updated_at": now,
        "approved_by": None,
        "approved_at": None,
        "denied_by": None,
        "denied_at": None,
        "sent_at": None,
        "sent_by": None,
        "sent_to": None,
    })
    _save_reviews(records)
    return report_id, "pending_review"


def get_report(report_id: str) -> Optional[Dict[str, Any]]:
    """Get a report by report_id, or None if not found."""
    records = _load_reviews()
    for r in records:
        if r.get("report_id") == report_id:
            return r
    return None


def list_pending_reports() -> List[Dict[str, Any]]:
    """List all reports with status pending_review."""
    records = _load_reviews()
    return [r for r in records if r.get("status") == "pending_review"]


def approve_report(report_id: str, approved_by: Optional[str] = None) -> bool:
    """Set report status to approved. Returns True if updated."""
    now = datetime.now(timezone.utc).isoformat()
    records = _load_reviews()
    for r in records:
        if r.get("report_id") == report_id:
            r["status"] = "approved"
            r["updated_at"] = now
            r["approved_by"] = approved_by
            r["approved_at"] = now
            _save_reviews(records)
            return True
    return False


def deny_report(report_id: str, denied_by: Optional[str] = None) -> bool:
    """Set report status to denied. Returns True if updated."""
    now = datetime.now(timezone.utc).isoformat()
    records = _load_reviews()
    for r in records:
        if r.get("report_id") == report_id:
            r["status"] = "denied"
            r["updated_at"] = now
            r["denied_by"] = denied_by
            r["denied_at"] = now
            _save_reviews(records)
            return True
    return False


def send_report_to_client(
    report_id: str,
    sent_by: Optional[str] = None,
    sent_to: Optional[str] = None,
) -> bool:
    """Send report to client only if status is approved. Sets status to sent and appends to send log. Returns True if sent."""
    records = _load_reviews()
    report = None
    for r in records:
        if r.get("report_id") == report_id:
            report = r
            break
    if not report or report.get("status") != "approved":
        return False
    now = datetime.now(timezone.utc).isoformat()
    report["status"] = "sent"
    report["updated_at"] = now
    report["sent_at"] = now
    report["sent_by"] = sent_by
    report["sent_to"] = sent_to
    _save_reviews(records)
    entries = _load_send_log()
    entries.append({
        "report_id": report_id,
        "brand_id": report.get("brand_id"),
        "quarter": report.get("quarter"),
        "sent_at": now,
        "sent_by": sent_by,
        "sent_to": sent_to,
    })
    _save_send_log(entries)
    return True


def get_send_log(limit: int = 100) -> List[Dict[str, Any]]:
    """Return the most recent send log entries (newest first), limited to `limit`."""
    entries = _load_send_log()
    entries = list(reversed(entries))[:limit]
    return entries
