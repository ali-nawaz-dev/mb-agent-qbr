from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterable, List, Optional

from .models import Insight


def write_insights_json(
    brand_id: str,
    quarter: str,
    insights: Iterable[Insight],
    output_path: Path,
    trend_views: Optional[List[Any]] = None,
) -> None:
    payload: dict = {
        "brand_id": brand_id,
        "quarter": quarter,
        "insights": [i.model_dump() for i in insights],
    }
    if trend_views is not None:
        payload["trend_views"] = trend_views
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def write_insights_csv(
    insights: Iterable[Insight],
    output_path: Path,
) -> None:
    rows: List[dict] = []
    for i in insights:
        base = i.model_dump()
        # Flatten supporting_values one level for convenience
        supporting = base.pop("supporting_values", {}) or {}
        flat_supporting = {f"supporting_{k}": v for k, v in supporting.items()}
        rows.append({**base, **flat_supporting})

    if not rows:
        # Still create an empty file with headers for consistency
        fieldnames = [
            "brand_id",
            "quarter",
            "metric_id",
            "metric_name",
            "insight_type",
            "summary_text",
        ]
    else:
        fieldnames = list(rows[0].keys())

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

