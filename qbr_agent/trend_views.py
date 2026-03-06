"""
Structured trend views: QoQ, MoM, and narrative callouts.

Builds TrendView and TrendCallout from TrendComputationResult for use in
the deck, insights log, and dashboard. Supports "New high", "First decline",
spikes/drops, and definition-change callouts.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .models import TrendCallout, TrendComputationResult, TrendView


def _series_to_dict_list(series: List[Tuple[str, float]]) -> List[Dict[str, Any]]:
    return [{"period": label, "value": value} for label, value in series]


def _mom_to_dict_list(mom_changes: List[Tuple[str, float]]) -> List[Dict[str, Any]]:
    return [{"period": label, "change_pct": pct} for label, pct in mom_changes]


def build_trend_view(
    result: TrendComputationResult,
    metric_name: str,
    quarter: str,
    prior_quarter_label: Optional[str] = None,
    definition_changed: bool = False,
) -> TrendView:
    """
    Convert a TrendComputationResult into a structured TrendView with
    narrative callouts (spikes, drops, new high/low, etc.).
    """
    callouts: List[TrendCallout] = []

    if definition_changed:
        callouts.append(
            TrendCallout(
                metric_id=result.metric_id,
                period_label=quarter,
                callout_type="definition_change",
                short_text="Metric definition changed this quarter; compare with prior quarters with care.",
            )
        )

    for period_label, change_pct in result.spikes:
        callouts.append(
            TrendCallout(
                metric_id=result.metric_id,
                period_label=period_label,
                callout_type="spike",
                short_text=f"Notable increase (+{change_pct:.1%})",
                change_pct=change_pct,
            )
        )
    for period_label, change_pct in result.drops:
        callouts.append(
            TrendCallout(
                metric_id=result.metric_id,
                period_label=period_label,
                callout_type="drop",
                short_text=f"Notable decline ({change_pct:.1%})",
                change_pct=change_pct,
            )
        )

    # Simple "new high" / "new low" if we have series
    if result.series:
        values = [v for (_, v) in result.series]
        if values:
            max_val = max(values)
            min_val = min(values)
            last_label, last_val = result.series[-1]
            if last_val >= max_val and len(values) > 1:
                callouts.append(
                    TrendCallout(
                        metric_id=result.metric_id,
                        period_label=last_label,
                        callout_type="new_high",
                        short_text="New high for the period",
                        supporting_value=last_val,
                    )
                )
            if last_val <= min_val and len(values) > 1 and last_val < max_val:
                callouts.append(
                    TrendCallout(
                        metric_id=result.metric_id,
                        period_label=last_label,
                        callout_type="new_low",
                        short_text="New low for the period",
                        supporting_value=last_val,
                    )
                )

    return TrendView(
        metric_id=result.metric_id,
        metric_name=metric_name,
        quarter=quarter,
        series=_series_to_dict_list(list(result.series)),
        qoq_change=result.qoq_change,
        qoq_prior_quarter=prior_quarter_label,
        mom_changes=_mom_to_dict_list(list(result.mom_changes)),
        callouts=callouts,
        definition_changed=definition_changed,
    )


def build_trend_views(
    results: List[TrendComputationResult],
    metric_name_map: Dict[str, str],
    quarter: str,
    prior_quarter_label: Optional[str] = None,
    definition_changed_metrics: Optional[set] = None,
) -> List[TrendView]:
    """Build TrendView list from TrendComputationResult list."""
    definition_changed_metrics = definition_changed_metrics or set()
    views: List[TrendView] = []
    for r in results:
        views.append(
            build_trend_view(
                r,
                metric_name_map.get(r.metric_id, r.metric_id),
                quarter,
                prior_quarter_label=prior_quarter_label,
                definition_changed=r.metric_id in definition_changed_metrics,
            )
        )
    return views
