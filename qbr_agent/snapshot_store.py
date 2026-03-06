"""
KPI snapshot store and prior-QBR retrieval.

Persists per-brand, per-quarter KPI snapshots after each run so future runs
can load historical context for true QoQ trend analysis and continuity
with prior QBRs. Supports local JSON files (development) and can be
extended for S3/DB in production.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .models import KPIRecord, KPISnapshot, KPISnapshotRecord, PriorQBRRef


def _quarter_sort_key(q: str) -> tuple:
    """Parse '2024Q4' -> (2024, 4) for ordering."""
    try:
        y, q = q.split("Q")
        return (int(y), int(q))
    except (ValueError, AttributeError):
        return (0, 0)


def save_snapshot(
    brand_id: str,
    quarter: str,
    kpi_records: List[KPIRecord],
    snapshot_dir: Path,
    source_run_id: Optional[str] = None,
) -> Path:
    """
    Save a KPI snapshot for this brand/quarter so it can be loaded as
    historical context in future runs.
    """
    records = [
        KPISnapshotRecord(
            brand_id=r.brand_id,
            quarter=quarter,
            metric_id=r.metric_id,
            period_label=r.period.label,
            value=r.value,
            dimensions=r.dimensions,
        )
        for r in kpi_records
    ]
    snapshot = KPISnapshot(
        brand_id=brand_id,
        quarter=quarter,
        recorded_at=datetime.now(timezone.utc).isoformat(),
        records=records,
        source_run_id=source_run_id,
    )
    out_dir = snapshot_dir / brand_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{quarter}.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(snapshot.model_dump(), f, indent=2)
    return path


def load_snapshot(
    brand_id: str,
    quarter: str,
    snapshot_dir: Path,
) -> Optional[KPISnapshot]:
    """Load a single snapshot for brand/quarter if it exists."""
    path = snapshot_dir / brand_id / f"{quarter}.json"
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return KPISnapshot.model_validate(data)


def list_quarters_available(brand_id: str, snapshot_dir: Path) -> List[str]:
    """List quarters that have a stored snapshot for this brand, newest first."""
    out_dir = snapshot_dir / brand_id
    if not out_dir.exists():
        return []
    quarters = [
        f.stem for f in out_dir.iterdir()
        if f.suffix == ".json" and f.stem not in ("", ".")
    ]
    quarters.sort(key=_quarter_sort_key, reverse=True)
    return quarters


def load_historical_snapshots(
    brand_id: str,
    current_quarter: str,
    snapshot_dir: Path,
    horizon_quarters: int = 4,
) -> List[KPISnapshot]:
    """
    Load prior snapshots for this brand (excluding current_quarter) for
    the last horizon_quarters quarters. Used to merge with current run
    data for QoQ and multi-quarter trend views.
    """
    available = list_quarters_available(brand_id, snapshot_dir)
    # Exclude current quarter; take up to horizon_quarters
    prior = [q for q in available if q != current_quarter][:horizon_quarters]
    snapshots: List[KPISnapshot] = []
    for q in prior:
        s = load_snapshot(brand_id, q, snapshot_dir)
        if s:
            snapshots.append(s)
    return snapshots


def snapshot_to_kpi_records(snapshot: KPISnapshot) -> List[KPIRecord]:
    """Convert a stored snapshot back to KPIRecord list (minimal Period)."""
    from .models import Period, PeriodGranularity
    from datetime import date

    records: List[KPIRecord] = []
    for r in snapshot.records:
        # Reconstruct a minimal period; use label for start/end if needed
        try:
            # Assume period_label like "2024-10" or "2024Q4"
            if "Q" in r.period_label:
                y, q = r.period_label.split("Q")
                y, q = int(y), int(q)
                month = q * 3
                start = date(y, month - 2, 1)
                end = date(y, month, 1)  # simplified
            else:
                parts = r.period_label.split("-")
                if len(parts) >= 2:
                    y, m = int(parts[0]), int(parts[1])
                    start = date(y, m, 1)
                    if m == 12:
                        end = date(y, 12, 31)
                    else:
                        end = date(y, m + 1, 1)  # simplified
                else:
                    start = date(2000, 1, 1)
                    end = date(2000, 12, 31)
        except (ValueError, IndexError):
            start = date(2000, 1, 1)
            end = date(2000, 12, 31)
        period = Period(
            label=r.period_label,
            start_date=start,
            end_date=end,
            granularity=PeriodGranularity.MONTH if "Q" not in r.period_label else PeriodGranularity.QUARTER,
        )
        records.append(
            KPIRecord(
                brand_id=r.brand_id,
                metric_id=r.metric_id,
                period=period,
                value=r.value,
                dimensions=r.dimensions,
            )
        )
    return records


def get_prior_qbr_refs(
    brand_id: str,
    quarter: str,
    snapshot_dir: Path,
    decks_base_url: Optional[str] = None,
    insights_base_url: Optional[str] = None,
    horizon_quarters: int = 4,
) -> List[PriorQBRRef]:
    """
    Build references to prior QBRs (snapshot + optional deck/insights URLs).
    Used for continuity and definition alignment.
    """
    prior_quarters = [
        q for q in list_quarters_available(brand_id, snapshot_dir)
        if q != quarter
    ][:horizon_quarters]
    refs: List[PriorQBRRef] = []
    for q in prior_quarters:
        deck_url = None
        insights_json_url = None
        insights_csv_url = None
        if decks_base_url:
            deck_url = f"{decks_base_url.rstrip('/')}/{brand_id}/{q}/{brand_id}_{q}_QBR.pptx"
        if insights_base_url:
            insights_json_url = f"{insights_base_url.rstrip('/')}/{brand_id}/{q}/{brand_id}_{q}_insights.json"
            insights_csv_url = f"{insights_base_url.rstrip('/')}/{brand_id}/{q}/{brand_id}_{q}_insights.csv"
        refs.append(
            PriorQBRRef(
                brand_id=brand_id,
                quarter=q,
                deck_url=deck_url,
                insights_json_url=insights_json_url,
                insights_csv_url=insights_csv_url,
                snapshot_id=f"{brand_id}/{q}",
            )
        )
    return refs
