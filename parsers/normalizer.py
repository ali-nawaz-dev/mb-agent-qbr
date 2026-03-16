"""
Normalizer: ExtractedDocument → KPIRecord[] + MetricDefinition[] + DataQualityIssue[]

This is the bridge between the parser layer (which speaks ExtractedDocument) and the
pipeline layer (which speaks KPIRecord). It handles two data shapes:

  Shape A — Full row-level table (canonical schema):
      Each row has: brand_id, metric_id, metric_name, value, period_label,
                    period_start_date, period_end_date
      Produced by: CSV and Excel files with per-row metric layout.

  Shape B — Flat metrics dict (aggregated):
      ExtractedDocument.metrics = {"gmv": 125000.0, "roas": 3.4, ...}
      Produced by: Excel pivot outputs, PDFs, PPT slides.
      Synthesized into one KPIRecord per metric using the document's quarter/brand_id.

Both shapes run through DQ checks before returning.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from parsers.schemas import ExtractedDocument
from qbr_agent.models import (
    Brand,
    DataQualityIssue,
    KPIRecord,
    MetricDefinition,
    Period,
    PeriodGranularity,
)

# ---------------------------------------------------------------------------
# Field mapping loader
# ---------------------------------------------------------------------------

def _load_field_mapping(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# ---------------------------------------------------------------------------
# Period parsing helpers
# ---------------------------------------------------------------------------

_QUARTER_RE = re.compile(r"(\d{4})[Qq]([1-4])")
_MONTH_RE = re.compile(r"(\d{4})-(\d{1,2})")


def _parse_period_label(label: str) -> Period:
    """Convert a period label string into a Period model."""
    s = label.strip()

    # 2024Q4 / 2024q4
    m = _QUARTER_RE.fullmatch(s)
    if m:
        y, q = int(m.group(1)), int(m.group(2))
        month_end = q * 3
        month_start = month_end - 2
        start = date(y, month_start, 1)
        # Last day of quarter-end month
        next_month = date(y, month_end + 1, 1) if month_end < 12 else date(y + 1, 1, 1)
        from datetime import timedelta
        end = next_month - timedelta(days=1)
        return Period(label=s, start_date=start, end_date=end, granularity=PeriodGranularity.QUARTER)

    # 2024-10 or 2024-10-01
    m = _MONTH_RE.match(s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        start = date(y, mo, 1)
        if mo == 12:
            end = date(y, 12, 31)
        else:
            from datetime import timedelta
            end = date(y, mo + 1, 1) - timedelta(days=1)
        return Period(label=s, start_date=start, end_date=end, granularity=PeriodGranularity.MONTH)

    # ISO datetime string fallback
    try:
        dt = datetime.fromisoformat(s[:10])
        d = dt.date()
        return Period(label=s, start_date=d, end_date=d, granularity=PeriodGranularity.MONTH)
    except (ValueError, TypeError):
        pass

    # Unknown — return a placeholder so we don't drop the record
    return Period(
        label=s,
        start_date=date(2000, 1, 1),
        end_date=date(2000, 12, 31),
        granularity=PeriodGranularity.QUARTER,
    )


def _parse_dates(start_raw: Any, end_raw: Any, label: str) -> Tuple[date, date]:
    """Parse period_start_date / period_end_date from raw row values."""
    def _to_date(v: Any) -> Optional[date]:
        if v is None:
            return None
        s = str(v).strip()
        if not s or s.lower() in ("nan", "none", "nat", ""):
            return None
        try:
            return datetime.fromisoformat(s[:10]).date()
        except (ValueError, TypeError):
            return None

    start = _to_date(start_raw)
    end = _to_date(end_raw)
    if start and end:
        return start, end
    # Fall back to deriving from label
    p = _parse_period_label(label)
    return p.start_date, p.end_date


# ---------------------------------------------------------------------------
# Shape A — row-level table normalization
# ---------------------------------------------------------------------------

def _normalize_table_rows(
    rows: List[Dict[str, Any]],
    brand_id_override: Optional[str],
    quarter_override: Optional[str],
    fm: Dict[str, Any],
) -> Tuple[List[KPIRecord], List[MetricDefinition], List[DataQualityIssue]]:
    """Normalize a list of row dicts (canonical or remapped schema) to KPIRecords."""
    fields = fm.get("fields", {})
    dimensions_cfg = fm.get("dimensions", {})

    # Build reverse alias map: source_column_name → canonical_name
    alias: Dict[str, str] = {}
    for canonical, cfg in fields.items():
        src = (cfg or {}).get("source")
        if src:
            alias[src] = canonical

    def _get(row: Dict[str, Any], canonical: str) -> Any:
        """Fetch field by canonical name or alias."""
        if canonical in row:
            return row[canonical]
        src = (fields.get(canonical) or {}).get("source")
        if src and src in row:
            return row[src]
        return None

    kpi_records: List[KPIRecord] = []
    metric_defs: Dict[str, MetricDefinition] = {}
    dq: List[DataQualityIssue] = []

    for i, row in enumerate(rows):
        bid = str(_get(row, "brand_id") or brand_id_override or "").strip()
        if not bid:
            dq.append(DataQualityIssue(
                brand_id="", metric_id=None, period_label=None,
                issue_type="missing_brand_id", severity="high",
                message=f"Row {i}: brand_id missing — row skipped.",
            ))
            continue

        period_label = str(_get(row, "period_label") or _get(row, "period") or quarter_override or "").strip()
        if not period_label:
            dq.append(DataQualityIssue(
                brand_id=bid, metric_id=None, period_label=None,
                issue_type="missing_period", severity="high",
                message=f"Row {i} brand={bid}: period_label missing — row skipped.",
            ))
            continue

        metric_id = str(_get(row, "metric_id") or "").strip()
        metric_name = str(_get(row, "metric_name") or metric_id).strip()
        if not metric_id:
            dq.append(DataQualityIssue(
                brand_id=bid, metric_id=None, period_label=period_label,
                issue_type="missing_metric_id", severity="medium",
                message=f"Row {i} brand={bid}: metric_id missing — row skipped.",
            ))
            continue

        raw_value = _get(row, "value")
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            dq.append(DataQualityIssue(
                brand_id=bid, metric_id=metric_id, period_label=period_label,
                issue_type="invalid_value", severity="medium",
                message=f"Row {i} brand={bid} metric={metric_id}: non-numeric value {raw_value!r} — skipped.",
            ))
            continue

        start, end = _parse_dates(
            _get(row, "period_start_date"),
            _get(row, "period_end_date"),
            period_label,
        )
        delta = (end - start).days
        gran = PeriodGranularity.QUARTER if delta > 40 else PeriodGranularity.MONTH
        period = Period(label=period_label, start_date=start, end_date=end, granularity=gran)

        dimensions: Dict[str, Any] = {}
        for dim_name, dim_cfg in dimensions_cfg.items():
            src = (dim_cfg or {}).get("source", dim_name)
            val = row.get(src) or row.get(dim_name)
            if val is not None and str(val).lower() not in ("nan", "none", "nat", ""):
                dimensions[dim_name] = val

        kpi_records.append(KPIRecord(
            brand_id=bid,
            metric_id=metric_id,
            period=period,
            value=value,
            dimensions=dimensions,
        ))

        if metric_id not in metric_defs:
            metric_defs[metric_id] = MetricDefinition(metric_id=metric_id, name=metric_name)

    return kpi_records, list(metric_defs.values()), dq


# ---------------------------------------------------------------------------
# Shape B — flat metrics dict normalization
# ---------------------------------------------------------------------------

def _normalize_flat_metrics(
    metrics: Dict[str, float],
    brand_id: str,
    quarter: str,
) -> Tuple[List[KPIRecord], List[MetricDefinition], List[DataQualityIssue]]:
    """Normalize a flat metric_id→value dict (e.g. from Excel/PDF) to KPIRecords."""
    period = _parse_period_label(quarter)
    kpi_records: List[KPIRecord] = []
    metric_defs: List[MetricDefinition] = []
    dq: List[DataQualityIssue] = []

    for metric_id, value in metrics.items():
        mid = str(metric_id).strip()
        if not mid:
            continue
        try:
            v = float(value)
        except (TypeError, ValueError):
            dq.append(DataQualityIssue(
                brand_id=brand_id, metric_id=mid, period_label=quarter,
                issue_type="invalid_value", severity="medium",
                message=f"Metric {mid}: non-numeric value {value!r} — skipped.",
            ))
            continue
        kpi_records.append(KPIRecord(
            brand_id=brand_id,
            metric_id=mid,
            period=period,
            value=v,
        ))
        metric_defs.append(MetricDefinition(metric_id=mid, name=mid))

    return kpi_records, metric_defs, dq


# ---------------------------------------------------------------------------
# DQ — statistical checks on final KPIRecord list
# ---------------------------------------------------------------------------

_ZERO_SEQUENCE_THRESHOLD = 3   # flag if >= N consecutive zeros
_QOQ_DROP_THRESHOLD = 0.60     # flag if value drops > 60% vs prior value in series


def run_dq_checks(
    kpi_records: List[KPIRecord],
    brand_id: str,
    quarter: str,
) -> List[DataQualityIssue]:
    """Statistical DQ on the full ingested KPIRecord set."""
    issues: List[DataQualityIssue] = []

    # Group by metric
    by_metric: Dict[str, List[float]] = {}
    for r in kpi_records:
        by_metric.setdefault(r.metric_id, []).append(r.value)

    for metric_id, values in by_metric.items():
        # Zero-value check
        zeros = sum(1 for v in values if v == 0.0)
        if zeros >= _ZERO_SEQUENCE_THRESHOLD:
            issues.append(DataQualityIssue(
                brand_id=brand_id, metric_id=metric_id, period_label=quarter,
                issue_type="zero_sequence", severity="warning",
                message=f"Metric {metric_id} has {zeros} zero values — possible missing data.",
                details={"zero_count": zeros, "total": len(values)},
            ))

        # Extreme QoQ drop (within this file's series)
        if len(values) >= 2:
            for j in range(1, len(values)):
                prev, curr = values[j - 1], values[j]
                if prev != 0 and curr / prev < (1 - _QOQ_DROP_THRESHOLD):
                    drop_pct = (prev - curr) / prev
                    issues.append(DataQualityIssue(
                        brand_id=brand_id, metric_id=metric_id, period_label=quarter,
                        issue_type="large_drop", severity="warning",
                        message=f"Metric {metric_id}: {drop_pct:.0%} drop detected — validate source data.",
                        details={"from": prev, "to": curr, "drop_pct": round(drop_pct, 3)},
                    ))

    return issues


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

NormalizationResult = Tuple[
    List[KPIRecord],
    List[MetricDefinition],
    List[DataQualityIssue],
]


def normalize(
    doc: ExtractedDocument,
    field_mapping_path: Path,
    quarter_override: Optional[str] = None,
    brand_id_override: Optional[str] = None,
) -> NormalizationResult:
    """
    Normalize an ExtractedDocument into typed KPIRecord objects.

    Priority:
      1. Full row-level tables (canonical schema) — most precise
      2. Flat metrics dict — aggregated fallback for Excel/PDF/PPTX

    Returns (kpi_records, metric_definitions, dq_issues).
    Raises ValueError if brand_id and quarter cannot be resolved.
    """
    fm = _load_field_mapping(field_mapping_path)

    brand_id = (brand_id_override or doc.brand_id or "").strip()
    quarter = (quarter_override or doc.quarter or "").strip()

    if not brand_id:
        raise ValueError(
            "brand_id could not be determined from the file. "
            "Ensure the file contains a 'brand_id' column or pass it explicitly."
        )
    if not quarter:
        raise ValueError(
            "quarter could not be determined from the file. "
            "Ensure the file contains a 'period_label' / 'period' column or pass it explicitly."
        )

    kpis: List[KPIRecord] = []
    metric_defs: List[MetricDefinition] = []
    dq: List[DataQualityIssue] = []

    # --- Shape A: use table rows if present and have metric_id + value columns ---
    if doc.tables:
        for tbl in doc.tables:
            rows = tbl.get("rows") or []
            cols = {str(c).lower() for c in (tbl.get("columns") or [])}
            has_metric_id = bool({"metric_id", "metric id"} & cols)
            has_value = bool({"value"} & cols)
            if rows and (has_metric_id or has_value):
                k, m, d = _normalize_table_rows(rows, brand_id, quarter, fm)
                kpis.extend(k)
                metric_defs.extend(m)
                dq.extend(d)

    # --- Shape B: fall back to flat metrics dict if tables gave nothing ---
    if not kpis and doc.metrics:
        k, m, d = _normalize_flat_metrics(doc.metrics, brand_id, quarter)
        kpis.extend(k)
        metric_defs.extend(m)
        dq.extend(d)

    if not kpis:
        raise ValueError(
            f"No KPI records could be extracted from {doc.source_path!r}. "
            "Check that the file has metric_id/value columns or numeric metric data."
        )

    # Deduplicate metric definitions
    seen_mids: set = set()
    unique_metric_defs: List[MetricDefinition] = []
    for md in metric_defs:
        if md.metric_id not in seen_mids:
            seen_mids.add(md.metric_id)
            unique_metric_defs.append(md)

    # Statistical DQ checks on the full record set
    dq.extend(run_dq_checks(kpis, brand_id, quarter))

    return kpis, unique_metric_defs, dq
