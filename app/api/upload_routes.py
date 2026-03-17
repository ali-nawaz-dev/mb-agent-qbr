"""Upload API — browser multipart + flexible JSON ingest for GPT Actions + S3 ingest."""
from __future__ import annotations

import base64
import os
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from app.dependencies import optional_api_key
from app.settings import UPLOAD_DIR
from parsers.ingestion_pipeline import run_ingestion

router = APIRouter()

# Field name aliases GPT may use instead of the canonical names
_FILENAME_KEYS = ("filename", "file_name", "name", "file")
_TEXT_KEYS = ("content", "text", "file_content", "data", "csv_content",
              "file_text", "raw_content", "body", "contents")
_B64_KEYS = ("content_base64", "base64", "file_base64", "encoded_content",
             "base64_content", "data_base64")


def _extract(body: dict[str, Any]) -> tuple[str, bytes]:
    """Pull filename + bytes out of any JSON shape the GPT might send."""
    filename = next((str(body[k]) for k in _FILENAME_KEYS if body.get(k)), None)
    if not filename:
        raise HTTPException(400, f"Missing filename. Expected one of: {_FILENAME_KEYS}")

    # Plain-text content takes priority for CSV/TXT
    suffix = Path(filename).suffix.lower()
    text_val = next((body[k] for k in _TEXT_KEYS if body.get(k)), None)
    b64_val = next((body[k] for k in _B64_KEYS if body.get(k)), None)

    if text_val and (suffix in {".csv", ".txt"} or not b64_val):
        return filename, str(text_val).encode("utf-8")

    if b64_val:
        raw = (
            str(b64_val)
            .strip().replace("\n", "").replace("\r", "").replace(" ", "")
            .replace("-", "+").replace("_", "/")
        )
        raw += "=" * ((4 - len(raw) % 4) % 4)
        try:
            return filename, base64.b64decode(raw)
        except Exception:
            raise HTTPException(400, "content_base64 is not valid base64")

    # Last resort: any remaining string value large enough to be file content
    for v in body.values():
        if isinstance(v, str) and len(v) > 20 and v != filename:
            return filename, v.encode("utf-8")

    raise HTTPException(
        400,
        f"No file content found. Send 'content' (plain text) or 'content_base64' (base64)."
    )


def _ingest_bytes(content: bytes, filename: str) -> dict:
    """Save bytes to a temp path and run the ingestion pipeline."""
    suffix = Path(filename).suffix.lower()
    allowed = {".csv", ".xlsx", ".xls", ".pptx", ".ppt", ".pdf", ".txt"}
    if suffix not in allowed:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Allowed: {sorted(allowed)}")
    doc_id = str(uuid.uuid4())
    upload_path = UPLOAD_DIR / doc_id
    upload_path.mkdir(parents=True, exist_ok=True)
    path = upload_path / filename
    path.write_bytes(content)
    try:
        result = run_ingestion(path, doc_id=doc_id, original_filename=filename)
        return result.model_dump()
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        raise HTTPException(422, f"Parse error: {e}")


@router.post("/upload", include_in_schema=False)
async def upload(
    file: UploadFile = File(...),
    _: None = Depends(optional_api_key),
):
    """Browser multipart upload — hidden from GPT Actions OpenAPI schema."""
    content = await file.read()
    return _ingest_bytes(content, file.filename or "file")


# Hidden legacy aliases so old GPT schema calls still work
@router.post("/upload/text", include_in_schema=False)
@router.post("/upload/base64", include_in_schema=False)
async def upload_legacy(
    request: Request,
    _: None = Depends(optional_api_key),
):
    """Legacy aliases — accept any JSON shape."""
    body = await request.json()
    filename, content = _extract(body)
    return _ingest_bytes(content, filename)


@router.post("/ingest")
async def ingest(
    request: Request,
    _: None = Depends(optional_api_key),
):
    """Index a file before generating a report.

    CSV/TXT: { "filename": "data.csv", "content": "<file text>" }
    Binary: { "filename": "deck.pdf", "content_base64": "<base64>" }

    Returns brand_id, quarter, preview_columns, preview rows.
    """
    body = await request.json()
    filename, content = _extract(body)
    return _ingest_bytes(content, filename)


class S3IngestRequest(BaseModel):
    bucket: Optional[str] = None   # overrides S3_BUCKET env var
    prefix: Optional[str] = None   # overrides S3_PREFIX env var


@router.post("/ingest/s3")
async def ingest_s3(
    body: S3IngestRequest,
    _: None = Depends(optional_api_key),
):
    """Ingest all CSV/Excel files from an S3 bucket/prefix into the QBR store.

    bucket and prefix are optional — falls back to S3_BUCKET and S3_PREFIX env vars.
    Raises 400 if neither is configured.
    Raises 502 on S3 access failure (bad credentials, wrong bucket, etc.).

    Returns per-file ingestion results plus a count summary.
    """
    from agent.tools import load_s3_folder

    bucket = (body.bucket or os.environ.get("S3_BUCKET", "")).strip()
    prefix = (body.prefix or os.environ.get("S3_PREFIX", "")).strip()

    if not bucket:
        raise HTTPException(
            status_code=400,
            detail=(
                "No S3 bucket specified. Pass 'bucket' in the request body "
                "or set the S3_BUCKET environment variable."
            ),
        )

    try:
        result = load_s3_folder(bucket, prefix)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    # load_s3_folder returns a plain dict already
    return result
