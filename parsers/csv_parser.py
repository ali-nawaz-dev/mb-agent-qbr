"""Parse CSV into ExtractedDocument (reuse canonical column names when present)."""
from pathlib import Path

import pandas as pd

from .schemas import ExtractedDocument


def _period_to_quarter(period: str) -> str:
    """Derive quarter label from period (e.g. 2024-10 -> 2024Q4, 2024Q4 -> 2024Q4)."""
    s = period.strip().upper()
    if s.startswith("Q") and len(s) >= 5:
        return s[:2] + s[2:].replace(" ", "")
    if "-" in s:
        parts = s.split("-")
        if len(parts) >= 2:
            try:
                y, m = int(parts[0]), int(parts[1])
                q = (m - 1) // 3 + 1
                return f"{y}Q{q}"
            except ValueError:
                pass
    return s


def parse_csv(path: Path) -> ExtractedDocument:
    df = pd.read_csv(path)
    metrics = {}
    quarter = None
    brand_id = None
    brand_name = None

    # Try canonical columns first (from field_mapping)
    if "metric_id" in df.columns and "value" in df.columns:
        for _, row in df.iterrows():
            mid = str(row.get("metric_id", ""))
            try:
                metrics[mid] = float(row.get("value", 0))
            except (TypeError, ValueError):
                pass
        if "period_label" in df.columns and not df.empty:
            quarter = str(df["period_label"].iloc[0])
        elif "period" in df.columns and not df.empty:
            first_period = str(df["period"].iloc[0]).strip()
            if first_period:
                quarter = _period_to_quarter(first_period)
        if "brand_id" in df.columns and not df.empty:
            brand_id = str(df["brand_id"].iloc[0])
        if "brand_name" in df.columns and not df.empty:
            brand_name = str(df["brand_name"].iloc[0])
    else:
        # Heuristic: numeric columns as metrics
        for col in df.select_dtypes(include=["number"]).columns:
            metrics[str(col)] = float(df[col].sum()) if df[col].notna().any() else 0.0
        if df.shape[0] > 0 and "quarter" in df.columns:
            quarter = str(df["quarter"].iloc[0])
        elif df.shape[0] > 0 and "Quarter" in df.columns:
            quarter = str(df["Quarter"].iloc[0])

    raw = df.to_csv(index=False) if not df.empty else ""
    return ExtractedDocument(
        source_path=str(path),
        source_type="csv",
        quarter=quarter,
        brand_id=brand_id,
        brand_name=brand_name,
        metrics=metrics,
        raw_text=raw[:50000],
        tables=[{"columns": list(df.columns), "rows": df.head(100).to_dict("records")}],
    )
