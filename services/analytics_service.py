"""
Analytics service (architecture naming). Thin facade over qbr_agent.history_service and trend logic.
For full pipeline use qbr_agent.pipeline; this layer exposes compare_quarters, detect_growth, detect_decline for reuse.
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence

from qbr_agent.history_service import compute_trends
from qbr_agent.models import KPIRecord


def compare_quarters(records: Sequence[KPIRecord]) -> List[Dict[str, Any]]:
    """Compute trend stats per metric (QoQ, MoM). Returns list of trend result dicts."""
    results = compute_trends(records)
    return [
        {
            "metric_id": r.metric_id,
            "series": r.series,
            "qoq_change": r.qoq_change,
            "mom_changes": r.mom_changes,
        }
        for r in results
    ]


def detect_growth(records: Sequence[KPIRecord]) -> List[Dict[str, Any]]:
    """Detect growth (spikes) from trend computation."""
    results = compute_trends(records)
    return [{"metric_id": r.metric_id, "spikes": r.spikes} for r in results if getattr(r, "spikes", None)]


def detect_decline(records: Sequence[KPIRecord]) -> List[Dict[str, Any]]:
    """Detect decline (drops) from trend computation."""
    results = compute_trends(records)
    return [{"metric_id": r.metric_id, "drops": r.drops} for r in results if getattr(r, "drops", None)]
