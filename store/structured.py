"""Structured data store: extracted documents and metrics (JSON files for MVP)."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.settings import DATA_STORE_DIR

DOCS_INDEX = DATA_STORE_DIR / "documents.json"
EXTRACTED_DIR = DATA_STORE_DIR / "extracted"


def _ensure_dir() -> None:
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)


def _load_index() -> List[Dict[str, Any]]:
    if not DOCS_INDEX.exists():
        return []
    with DOCS_INDEX.open("r", encoding="utf-8") as f:
        return json.load(f)


def _save_index(records: List[Dict[str, Any]]) -> None:
    _ensure_dir()
    with DOCS_INDEX.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def save_extracted(doc_id: str, extracted: Dict[str, Any], original_filename: str) -> None:
    _ensure_dir()
    path = EXTRACTED_DIR / f"{doc_id}.json"
    with path.open("w", encoding="utf-8") as f:
        json.dump(extracted, f, indent=2)
    index = _load_index()
    entry = {
        "doc_id": doc_id,
        "original_filename": original_filename,
        "source_path": extracted.get("source_path", ""),
        "source_type": extracted.get("source_type", ""),
        "quarter": extracted.get("quarter"),
        "brand_id": extracted.get("brand_id"),
        "brand_name": extracted.get("brand_name"),
    }
    existing = [i for i, r in enumerate(index) if r.get("doc_id") == doc_id]
    for i in reversed(existing):
        index.pop(i)
    index.append(entry)
    _save_index(index)


def get_extracted(doc_id: str) -> Optional[Dict[str, Any]]:
    path = EXTRACTED_DIR / f"{doc_id}.json"
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def list_documents() -> List[Dict[str, Any]]:
    return _load_index()


def get_metrics_for_brand_quarter(brand_id: str, quarter: str) -> Dict[str, float]:
    """Aggregate metrics from all extracted docs for this brand/quarter."""
    index = _load_index()
    combined = {}
    for rec in index:
        if rec.get("brand_id") != brand_id or rec.get("quarter") != quarter:
            continue
        doc = get_extracted(rec["doc_id"])
        if doc and doc.get("metrics"):
            for k, v in doc["metrics"].items():
                if isinstance(v, (int, float)):
                    combined[k] = combined.get(k, 0) + v
    return combined
