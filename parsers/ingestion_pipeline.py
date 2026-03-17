"""
Ingestion pipeline — single entry point for all data ingestion.

Flow:
  file (local temp path)
    → [1] parsers.parse_document()        → ExtractedDocument
    → [2] parsers.normalizer.normalize()  → KPIRecord[] + MetricDef[] + DQIssues
    → [3] store.structured.save_extracted()
    → [4] store.vector_store.add_document()
    → [5] qbr_agent.snapshot_store.save_snapshot()
    → IngestionResult

Called by:
  - app/api/upload_routes.py  (POST /upload, POST /ingest, POST /ingest/s3)
  - workers/ingestion_worker.py
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from parsers import parse_document
from parsers.normalizer import normalize
from store.structured import save_extracted
from store.vector_store import add_document as vector_add

_BASE_DIR = Path(__file__).resolve().parents[1]
_FIELD_MAPPING = _BASE_DIR / "config" / "field_mapping.yaml"
_SNAPSHOT_DIR = _BASE_DIR / "data" / "outputs" / "snapshots"


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------

class DQIssueSummary(BaseModel):
    issue_type: str
    severity: str
    message: str


class IngestionResult(BaseModel):
    doc_id: str
    filename: str
    source: str                       # "upload" or "s3://bucket/key"
    brand_id: Optional[str] = None
    quarter: Optional[str] = None
    kpi_count: int = 0
    metric_count: int = 0
    dq_issues: List[DQIssueSummary] = []
    preview_columns: List[str] = []
    preview_rows: List[List[str]] = []
    row_count: int = 0


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run_ingestion(
    path: Path,
    doc_id: Optional[str] = None,
    original_filename: Optional[str] = None,
    s3_source: Optional[str] = None,
    quarter_override: Optional[str] = None,
    brand_id_override: Optional[str] = None,
) -> IngestionResult:
    """
    Parse, normalize, and persist a data file.

    Args:
        path:              Local filesystem path to the file (may be a temp file).
        doc_id:            Optional stable ID; generated if omitted.
        original_filename: Human-readable filename stored in the index.
        s3_source:         When file came from S3, the s3://bucket/key URI.
                           Stored as source_path instead of the temp path.
        quarter_override:  Force a specific quarter label (e.g. "2024Q4").
        brand_id_override: Force a specific brand_id.

    Returns:
        IngestionResult with kpi_count, dq_issues, and preview data.

    Raises:
        ValueError: if the file cannot produce any KPI records.
        Exception:  propagated from parse / normalizer for caller to handle.
    """
    doc_id = doc_id or str(uuid.uuid4())
    filename = original_filename or path.name
    source = s3_source or str(path)

    # ── Step 1: Parse ─────────────────────────────────────────────────────
    doc = parse_document(path)
    doc.source_path = source  # override with canonical URI

    # ── Step 2: Normalize → KPIRecord[] ───────────────────────────────────
    kpi_records, metric_defs, dq_issues = normalize(
        doc,
        field_mapping_path=_FIELD_MAPPING,
        quarter_override=quarter_override,
        brand_id_override=brand_id_override,
    )

    brand_id = kpi_records[0].brand_id if kpi_records else doc.brand_id or ""
    quarter = kpi_records[0].period.label if kpi_records else doc.quarter or ""

    # ── Step 3: Structured store ───────────────────────────────────────────
    extracted_dict = doc.model_dump()
    extracted_dict["source_path"] = source
    extracted_dict["kpi_count"] = len(kpi_records)
    save_extracted(doc_id, extracted_dict, filename)

    # ── Step 4: Vector store (text search) ────────────────────────────────
    text_for_vector = (
        doc.raw_text
        or " ".join(doc.slides)
        or " ".join(f"{r.metric_id}={r.value}" for r in kpi_records[:50])
    )
    if text_for_vector:
        try:
            vector_add(
                doc_id,
                text_for_vector,
                {"filename": filename, "quarter": quarter, "brand_id": brand_id},
            )
        except Exception:
            pass  # Vector indexing failure is non-fatal; search degrades gracefully

    # ── Step 5: KPI snapshot (for pipeline Step 1) ────────────────────────
    if kpi_records and brand_id and quarter:
        from qbr_agent.snapshot_store import save_snapshot
        _SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        save_snapshot(
            brand_id=brand_id,
            quarter=quarter,
            kpi_records=kpi_records,
            snapshot_dir=_SNAPSHOT_DIR,
            source_run_id=doc_id,
        )

    # ── Build preview (first 10 rows of first table, or metrics) ──────────
    preview_columns: List[str] = []
    preview_rows: List[List[str]] = []
    row_count = 0

    if doc.tables:
        tbl = doc.tables[0]
        preview_columns = [str(c) for c in tbl.get("columns", [])]
        raw_rows = tbl.get("rows", [])
        row_count = len(raw_rows)

        def _cell(v: Any) -> str:
            if v is None:
                return ""
            s = str(v)
            return "" if s.lower() in ("nan", "none", "nat") else s

        preview_rows = [
            [_cell(row.get(col)) for col in preview_columns]
            for row in raw_rows[:10]
        ]
    elif doc.metrics:
        preview_columns = ["Metric", "Value"]
        preview_rows = [[k, str(v)] for k, v in list(doc.metrics.items())[:10]]
        row_count = len(doc.metrics)

    return IngestionResult(
        doc_id=doc_id,
        filename=filename,
        source=source,
        brand_id=brand_id or None,
        quarter=quarter or None,
        kpi_count=len(kpi_records),
        metric_count=len(metric_defs),
        dq_issues=[
            DQIssueSummary(
                issue_type=issue.issue_type,
                severity=issue.severity,
                message=issue.message,
            )
            for issue in dq_issues
        ],
        preview_columns=preview_columns,
        preview_rows=preview_rows,
        row_count=row_count,
    )
