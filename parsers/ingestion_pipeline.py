"""
Ingestion pipeline: parse document → save to structured store → index in vector store → copy by brand/quarter.

Single entry point for "upload → extract → store" used by the upload API and (optionally) workers.
"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Any, Dict

from app.settings import UPLOAD_DIR
from store.structured import save_extracted
from store.vector_store import add_document as vector_add

from parsers import parse_document


def run_ingestion(
    path: Path,
    doc_id: str | None = None,
    original_filename: str | None = None,
) -> Dict[str, Any]:
    """
    Parse the file at path, save extracted data, add to vector store, and copy to uploads/{brand_id}/{quarter}/ if known.
    Returns dict with doc_id, filename, quarter, brand_id (and source_path in extracted).
    """
    doc_id = doc_id or str(uuid.uuid4())
    filename = original_filename or path.name
    extracted = parse_document(path)
    extracted_dict = extracted.model_dump()
    extracted_dict["source_path"] = str(path)
    save_extracted(doc_id, extracted_dict, filename)

    text_for_vector = extracted.raw_text or " ".join(extracted.slides) or str(extracted.metrics)
    if text_for_vector:
        try:
            vector_add(
                doc_id,
                text_for_vector,
                {"filename": filename, "quarter": extracted.quarter, "brand_id": extracted.brand_id},
            )
        except Exception:
            pass

    if extracted.brand_id and extracted.quarter:
        by_bq = UPLOAD_DIR / extracted.brand_id / extracted.quarter
        by_bq.mkdir(parents=True, exist_ok=True)
        dest = by_bq / filename
        if dest != path and not dest.exists():
            shutil.copy2(path, dest)

    return {
        "doc_id": doc_id,
        "filename": filename,
        "quarter": extracted.quarter,
        "brand_id": extracted.brand_id,
    }
