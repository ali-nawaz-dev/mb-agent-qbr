from __future__ import annotations

from typing import List

from .models import Brand, Insight, InsightType, TrendComputationResult


def generate_insights_for_trends(
    brand: Brand,
    quarter: str,
    metric_name_map: dict[str, str],
    trends: List[TrendComputationResult],
) -> List[Insight]:
    """
    Simple, deterministic narrative generation for now.

    In production you can swap this out for an LLM call that follows
    a stricter style guide, but this keeps the system runnable offline.
    """
    insights: List[Insight] = []

    for t in trends:
        metric_id = t.metric_id
        metric_name = metric_name_map.get(metric_id, metric_id)
        if not t.series:
            continue

        latest_label, latest_val = t.series[-1]
        prev_label, prev_val = t.series[-2] if len(t.series) >= 2 else (None, None)

        if prev_val is not None and prev_val != 0:
            change_pct = (latest_val - prev_val) / abs(prev_val)
        else:
            change_pct = 0.0

        if change_pct > 0.05:
            direction = "increased"
            tone = "positive"
            insight_type = InsightType.TREND
        elif change_pct < -0.05:
            direction = "decreased"
            tone = "negative"
            insight_type = InsightType.TREND
        else:
            # Skip very small moves to reduce noise
            continue

        summary = (
            f"{metric_name} {direction} by {change_pct:.1%} in {latest_label} "
            f"for {brand.name}, reaching {latest_val:,.2f}."
        )

        # Slightly different framing by tone
        if tone == "positive":
            summary += " This supports the overall performance narrative for the quarter."
        else:
            summary += " This warrants attention in upcoming planning and optimizations."

        supporting_values = {
            "latest_period": latest_label,
            "latest_value": latest_val,
            "previous_period": prev_label,
            "previous_value": prev_val,
            "change_ratio": change_pct,
            "series": list(t.series),
        }

        insights.append(
            Insight(
                brand_id=brand.brand_id,
                quarter=quarter,
                metric_id=metric_id,
                metric_name=metric_name,
                insight_type=insight_type,
                summary_text=summary,
                supporting_values=supporting_values,
            )
        )

    return insights

