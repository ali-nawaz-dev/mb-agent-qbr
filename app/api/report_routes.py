"""Report API: download deck, insights, list reports, approve/deny/send (account manager review)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.dependencies import optional_api_key
from app.settings import OUTPUTS_DIR
from store.report_state import (
    append_send_log,
    get_report,
    list_reports,
    set_report,
)

try:
    from store import report_review
except ImportError:
    report_review = None

router = APIRouter()


class ApproveBody(BaseModel):
    approved_by: Optional[str] = None


class DenyBody(BaseModel):
    denied_by: Optional[str] = None


class SendBody(BaseModel):
    sent_by: Optional[str] = None
    sent_to: Optional[str] = None


def _safe_segment(s: str) -> str:
    return "".join(c for c in s if c.isalnum() or c in "_-")


@router.get("/download/deck/{brand_id}/{quarter}")
def download_deck(
    brand_id: str,
    quarter: str,
):
    """Download the latest generated QBR PowerPoint for this brand and quarter.
    No auth required — URL is safe to share and click directly in any browser."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    pptx_dir = OUTPUTS_DIR / "pptx"
    if not pptx_dir.exists():
        raise HTTPException(404, "No reports generated yet")
    candidates = list(pptx_dir.glob(f"{bid}_{q}_*.pptx"))
    if not candidates:
        raise HTTPException(404, f"No deck found for {brand_id} / {quarter}")
    path = max(candidates, key=lambda p: p.stat().st_mtime)
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=path.name,
        headers={"Content-Disposition": f"attachment; filename=\"{path.name}\""},
    )


@router.get("/deck/link/{brand_id}/{quarter}")
def deck_download_link(
    brand_id: str,
    quarter: str,
):
    """Get a clickable download URL for the latest QBR PowerPoint deck.
    Use this from GPT Actions instead of /download/deck — GPT cannot display
    binary files directly but CAN display a link the user clicks to download."""
    import os
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    pptx_dir = OUTPUTS_DIR / "pptx"
    if not pptx_dir.exists():
        raise HTTPException(404, "No reports generated yet")
    candidates = list(pptx_dir.glob(f"{bid}_{q}_*.pptx"))
    if not candidates:
        raise HTTPException(404, f"No deck found for {brand_id} / {quarter}")
    path = max(candidates, key=lambda p: p.stat().st_mtime)
    public_url = os.environ.get("QBR_PUBLIC_URL", "").rstrip("/")
    download_url = f"{public_url}/download/deck/{bid}/{q}" if public_url else f"/download/deck/{bid}/{q}"
    return {
        "brand_id": bid,
        "quarter": q,
        "filename": path.name,
        "download_url": download_url,
        "message": f"Click the link to download the QBR deck: {download_url}",
    }


@router.get("/insights/{brand_id}/{quarter}")
def get_insights(brand_id: str, quarter: str):
    """Return the insights log for a brand/quarter so the chat UI can render
    insight cards and a metrics summary after report generation."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")

    insights_file = OUTPUTS_DIR / "insights_logs" / f"{bid}_{q}_insights.json"
    if not insights_file.exists():
        raise HTTPException(404, f"No insights found for {brand_id} / {quarter}")

    try:
        data = json.loads(insights_file.read_text())
    except Exception as e:
        raise HTTPException(500, f"Could not read insights: {e}")

    insights = data.get("insights", data) if isinstance(data, dict) else data
    public_url = os.environ.get("QBR_PUBLIC_URL", "").rstrip("/")
    download_url = f"{public_url}/download/deck/{bid}/{q}" if public_url else f"/download/deck/{bid}/{q}"

    return {
        "brand_id": bid,
        "quarter": q,
        "download_url": download_url,
        "insights": insights,
    }


def _report_review_unavailable():
    raise HTTPException(503, "Report review is not available")


@router.get("/reports/pending")
def reports_pending(_: None = Depends(optional_api_key)):
    """List reports pending review (report_review store)."""
    if report_review is None:
        _report_review_unavailable()
    return {"reports": report_review.list_pending_reports()}


@router.get("/reports/send-log")
def reports_send_log(limit: int = 100, _: None = Depends(optional_api_key)):
    """Get send log entries (report_review store)."""
    if report_review is None:
        _report_review_unavailable()
    return {"entries": report_review.get_send_log(limit=limit)}


@router.get("/reports/{report_id}")
def report_get(report_id: str, _: None = Depends(optional_api_key)):
    """Get a report by id (report_review store)."""
    if report_review is None:
        _report_review_unavailable()
    report = report_review.get_report(report_id)
    if report is None:
        raise HTTPException(404, "Report not found")
    return report


@router.post("/reports/{report_id}/approve")
def report_approve_by_id(report_id: str, body: ApproveBody, _: None = Depends(optional_api_key)):
    """Approve a report by id (report_review store)."""
    if report_review is None:
        _report_review_unavailable()
    ok = report_review.approve_report(report_id, approved_by=body.approved_by)
    if not ok:
        raise HTTPException(404, "Report not found")
    return {"report_id": report_id, "status": "approved"}


@router.post("/reports/{report_id}/deny")
def report_deny_by_id(report_id: str, body: DenyBody, _: None = Depends(optional_api_key)):
    """Deny a report by id (report_review store)."""
    if report_review is None:
        _report_review_unavailable()
    ok = report_review.deny_report(report_id, denied_by=body.denied_by)
    if not ok:
        raise HTTPException(404, "Report not found")
    return {"report_id": report_id, "status": "denied"}


@router.post("/reports/{report_id}/send")
def report_send_by_id(report_id: str, body: SendBody, _: None = Depends(optional_api_key)):
    """Send report to client by id (report_review store). Only if status is approved."""
    if report_review is None:
        _report_review_unavailable()
    ok = report_review.send_report_to_client(
        report_id, sent_by=body.sent_by, sent_to=body.sent_to
    )
    if not ok:
        raise HTTPException(400, "Report not found or not approved")
    return {"report_id": report_id, "status": "sent"}


@router.get("/reports")
def reports_list(_: None = Depends(optional_api_key)):
    """List all reports with status (draft, pending_review, approved, denied, sent)."""
    return {"reports": list_reports()}


@router.post("/reports/{brand_id}/{quarter}/approve")
def report_approve(
    brand_id: str,
    quarter: str,
    _: None = Depends(optional_api_key),
):
    """Account manager: approve this report for sending to client."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    rec = get_report(bid, q)
    if not rec:
        raise HTTPException(404, f"No report found for {brand_id} / {quarter}")
    set_report(bid, q, status="approved")
    return {"brand_id": bid, "quarter": q, "status": "approved"}


@router.post("/reports/{brand_id}/{quarter}/deny")
def report_deny(
    brand_id: str,
    quarter: str,
    _: None = Depends(optional_api_key),
):
    """Account manager: deny this report (do not send to client)."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    rec = get_report(bid, q)
    if not rec:
        raise HTTPException(404, f"No report found for {brand_id} / {quarter}")
    set_report(bid, q, status="denied")
    return {"brand_id": bid, "quarter": q, "status": "denied"}


@router.post("/reports/{brand_id}/{quarter}/send")
def report_send(
    brand_id: str,
    quarter: str,
    _: None = Depends(optional_api_key),
):
    """Send this report to client and record in send log. Use after preview (on-demand) or after approval (automated flow)."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    rec = get_report(bid, q)
    if not rec:
        # Still allow send if deck exists (e.g. generated before we had report_state)
        pptx_dir = OUTPUTS_DIR / "pptx"
        if not pptx_dir.exists():
            raise HTTPException(404, f"No report found for {brand_id} / {quarter}")
        candidates = list(pptx_dir.glob(f"{bid}_{q}_*.pptx"))
        if not candidates:
            raise HTTPException(404, f"No deck found for {brand_id} / {quarter}")
    set_report(bid, q, status="sent")
    append_send_log(bid, q, recipient=None)
    return {"brand_id": bid, "quarter": q, "status": "sent", "message": "Report sent to client. Log recorded."}
