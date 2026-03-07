"""Parse Excel (xlsx) into ExtractedDocument – first sheet as table, detect metrics."""
from pathlib import Path

import pandas as pd

from .schemas import ExtractedDocument


def parse_excel(path: Path) -> ExtractedDocument:
    xl = pd.ExcelFile(path)
    sheets_text = []
    all_metrics = {}
    tables = []
    quarter = None
    brand_id = None
    brand_name = None

    for sheet_name in xl.sheet_names:
        df = pd.read_excel(xl, sheet_name=sheet_name)
        if df.empty:
            continue
        tables.append({"sheet": sheet_name, "columns": list(df.columns), "rows": df.head(100).to_dict("records")})
        sheets_text.append(f"Sheet: {sheet_name}\n{df.to_string(max_rows=50)}")
        # Numeric columns as potential metrics
        for col in df.select_dtypes(include=["number"]).columns:
            key = f"{sheet_name}_{col}" if len(xl.sheet_names) > 1 else str(col)
            all_metrics[key] = float(df[col].sum()) if df[col].notna().any() else 0.0
        if "quarter" in df.columns and quarter is None and not df.empty:
            quarter = str(df["quarter"].iloc[0])
        if "Quarter" in df.columns and quarter is None and not df.empty:
            quarter = str(df["Quarter"].iloc[0])
        if "brand_id" in df.columns and brand_id is None and not df.empty:
            brand_id = str(df["brand_id"].iloc[0])
        if "brand_name" in df.columns and brand_name is None and not df.empty:
            brand_name = str(df["brand_name"].iloc[0])

    raw = "\n\n".join(sheets_text)[:50000]
    return ExtractedDocument(
        source_path=str(path),
        source_type="excel",
        quarter=quarter,
        brand_id=brand_id,
        brand_name=brand_name,
        metrics=all_metrics,
        raw_text=raw,
        tables=tables,
    )
