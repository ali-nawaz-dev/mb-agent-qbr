"""Upload API: POST /upload."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.dependencies import optional_api_key
from app.settings import UPLOAD_DIR
from parsers.ingestion_pipeline import run_ingestion

router = APIRouter()


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    _: None = Depends(optional_api_key),
):
    """Upload a document. Supported: CSV, Excel (.xlsx), PPT (.pptx), PDF, TXT. File is parsed and stored for search and QBR generation."""
    suffix = Path(file.filename or "").suffix.lower()
    allowed = {".csv", ".xlsx", ".xls", ".pptx", ".ppt", ".pdf", ".txt"}
    if suffix not in allowed:
        raise HTTPException(400, f"Unsupported type. Allowed: {allowed}")
    doc_id = str(uuid.uuid4())
    upload_path = UPLOAD_DIR / doc_id
    upload_path.mkdir(parents=True, exist_ok=True)
    path = upload_path / (file.filename or "file")
    content = await file.read()
    path.write_bytes(content)
    try:
        result = run_ingestion(path, doc_id=doc_id, original_filename=file.filename or path.name)
    except Exception as e:
        raise HTTPException(422, f"Parse error: {e}")
    return result
