"""
Ingestion worker (architecture naming). Run ingestion for a file; can be invoked by a queue (Celery, SQS) in production.
Current: synchronous; same logic as POST /upload via parsers.ingestion_pipeline.
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict

from app.settings import UPLOAD_DIR
from parsers.ingestion_pipeline import run_ingestion


def run(file_path: str | Path, doc_id: str | None = None, original_filename: str | None = None) -> Dict[str, Any]:
    """
    Ingest a file: parse, save to structured store, index in vector store, copy by brand/quarter.
    file_path: path to the uploaded file (must already exist on disk).
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    doc_id = doc_id or str(uuid.uuid4())
    filename = original_filename or path.name
    return run_ingestion(path, doc_id=doc_id, original_filename=filename)
