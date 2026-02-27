from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Tuple

import pandas as pd
import yaml

from .models import DataQualityIssue, KPIRecord, MetricDefinition, Period, PeriodGranularity


def _load_field_mapping(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _parse_period(row: pd.Series) -> Period:
    label = str(row["period_label"])
    start = datetime.fromisoformat(str(row["period_start_date"])).date()
    end = datetime.fromisoformat(str(row["period_end_date"])).date()
    # Simple heuristic: treat anything longer than 40 days as a quarter
    delta_days = (end - start).days
    if delta_days > 40:
        granularity = PeriodGranularity.QUARTER
    elif delta_days > 3:
        granularity = PeriodGranularity.MONTH
    else:
        granularity = PeriodGranularity.MONTH
    return Period(label=label, start_date=start, end_date=end, granularity=granularity)


def ingest_quarterly_file(
    input_path: Path,
    field_mapping_path: Path,
) -> Tuple[List[KPIRecord], List[MetricDefinition], List[DataQualityIssue]]:
    """
    Ingest a quarterly CSV file for a single brand and normalize to KPIRecord objects.

    The column mapping is driven by config/field_mapping.yaml.
    """
    fm = _load_field_mapping(field_mapping_path)
    df = pd.read_csv(input_path)

    # Rename columns according to mapping
    rename_map = {v["source"]: k for k, v in fm["fields"].items() if "source" in v}
    df = df.rename(columns=rename_map)

    required_cols = [
        "brand_id",
        "brand_name",
        "period_label",
        "period_start_date",
        "period_end_date",
        "metric_id",
        "metric_name",
        "value",
    ]

    missing_required = [c for c in required_cols if c not in df.columns]
    data_quality: List[DataQualityIssue] = []

    if missing_required:
        data_quality.append(
            DataQualityIssue(
                brand_id=str(df["brand_id"].iloc[0]) if "brand_id" in df.columns and not df.empty else "",
                metric_id=None,
                period_label=None,
                issue_type="missing_required_columns",
                severity="high",
                message=f"Missing required columns: {missing_required}",
                details={"missing_columns": missing_required},
            )
        )
        # We still attempt to proceed with whatever is available.

    kpi_records: List[KPIRecord] = []
    metric_defs: dict[str, MetricDefinition] = {}

    for _, row in df.iterrows():
        try:
            period = _parse_period(row)
        except Exception as e:
            data_quality.append(
                DataQualityIssue(
                    brand_id=str(row.get("brand_id", "")),
                    metric_id=str(row.get("metric_id", "")),
                    period_label=str(row.get("period_label", "")),
                    issue_type="invalid_period",
                    severity="medium",
                    message=f"Could not parse period: {e}",
                    details={"row": row.to_dict()},
                )
            )
            continue

        metric_id = str(row["metric_id"])
        metric_name = str(row["metric_name"])

        # Collect metric definition (minimal)
        if metric_id not in metric_defs:
            metric_defs[metric_id] = MetricDefinition(
                metric_id=metric_id,
                name=metric_name,
            )

        try:
            value = float(row["value"])
        except Exception:
            data_quality.append(
                DataQualityIssue(
                    brand_id=str(row.get("brand_id", "")),
                    metric_id=metric_id,
                    period_label=period.label,
                    issue_type="invalid_value",
                    severity="medium",
                    message=f"Non-numeric value for metric {metric_id}",
                    details={"raw_value": row.get("value")},
                )
            )
            continue

        dimensions = {}
        # Optional dimensions from config
        for dim_name, dim_cfg in fm.get("dimensions", {}).items():
            src = dim_cfg.get("source")
            if src in row and not pd.isna(row[src]):
                dimensions[dim_name] = row[src]

        kpi_records.append(
            KPIRecord(
                brand_id=str(row["brand_id"]),
                metric_id=metric_id,
                period=period,
                value=value,
                dimensions=dimensions,
            )
        )

    return kpi_records, list(metric_defs.values()), data_quality

