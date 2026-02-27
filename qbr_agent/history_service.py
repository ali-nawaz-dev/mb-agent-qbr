from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple

from .models import KPIRecord, TrendComputationResult


def group_kpis_by_metric(records: Iterable[KPIRecord]) -> Dict[str, List[KPIRecord]]:
    grouped: Dict[str, List[KPIRecord]] = defaultdict(list)
    for r in records:
        grouped[r.metric_id].append(r)
    # Sort each metric's records by period start date
    for metric_id, recs in grouped.items():
        recs.sort(key=lambda r: r.period.start_date)
    return grouped


def compute_trends(
    records: Sequence[KPIRecord],
) -> List[TrendComputationResult]:
    """
    Compute simple trend stats per metric: QoQ change (if applicable),
    a sequence of period deltas, and basic spike/drop detection.
    """
    by_metric = group_kpis_by_metric(records)
    results: List[TrendComputationResult] = []

    for metric_id, recs in by_metric.items():
        series: List[Tuple[str, float]] = [(r.period.label, r.value) for r in recs]
        mom_changes: List[Tuple[str, float]] = []
        spikes: List[Tuple[str, float]] = []
        drops: List[Tuple[str, float]] = []

        for i in range(1, len(series)):
            prev_label, prev_val = series[i - 1]
            label, val = series[i]
            if prev_val == 0:
                change_pct = 0.0
            else:
                change_pct = (val - prev_val) / abs(prev_val)
            mom_changes.append((label, change_pct))

            # Very simple spike/drop thresholds; tune as needed.
            if change_pct >= 0.25:
                spikes.append((label, change_pct))
            elif change_pct <= -0.25:
                drops.append((label, change_pct))

        qoq_change = mom_changes[-1][1] if mom_changes else None

        results.append(
            TrendComputationResult(
                metric_id=metric_id,
                series=series,
                qoq_change=qoq_change,
                mom_changes=mom_changes,
                spikes=spikes,
                drops=drops,
            )
        )

    return results

