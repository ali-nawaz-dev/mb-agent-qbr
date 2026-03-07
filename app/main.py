"""
QBR AI Agent – FastAPI app.

Endpoints:
- POST /upload – upload a document (CSV, Excel, PPT, PDF, TXT); parse and store.
- GET /documents – list ingested documents.
- POST /ask – send a natural-language question; agent reasons and uses tools, returns answer.
- GET /download/deck/{brand_id}/{quarter} – download generated QBR deck.

For GPT Store / connectors: use OpenAPI at /openapi.json. Optional auth via QBR_API_KEY (Bearer or X-API-Key).
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel

from app.settings import UPLOAD_DIR, OUTPUTS_DIR
from parsers import parse_document
from store.structured import save_extracted, list_documents, get_extracted
from store.vector_store import add_document as vector_add

# Load .env for API keys
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(
    title="QBR AI Agent",
    description="Upload documents, ask questions, generate QBR reports. Use with GPT Store Actions or any HTTP connector.",
)

_STATIC_DIR = Path(__file__).resolve().parent / "static"

# Optional API key for hosted deployments (GPT Store, connectors). Set QBR_API_KEY in env.
def _optional_api_key(request: Request) -> None:
    key = os.environ.get("QBR_API_KEY", "").strip()
    if not key:
        return
    auth = request.headers.get("Authorization") or request.headers.get("X-API-Key")
    if not auth:
        raise HTTPException(401, "Missing Authorization or X-API-Key")
    if auth.startswith("Bearer "):
        token = auth[7:].strip()
    else:
        token = auth.strip()
    if token != key:
        raise HTTPException(403, "Invalid API key")


@app.get("/")
def index():
    """Serve the chat UI (agent interface)."""
    index_html = _STATIC_DIR / "index.html"
    if not index_html.exists():
        return {"name": "QBR AI Agent", "docs": "/docs", "endpoints": {"upload": "POST /upload", "documents": "GET /documents", "ask": "POST /ask"}}
    return FileResponse(index_html, media_type="text/html")


@app.get("/api")
def api_info():
    """API info and links."""
    return {
        "name": "QBR AI Agent",
        "docs": "/docs",
        "endpoints": {
            "upload": "POST /upload",
            "documents": "GET /documents",
            "ask": "POST /ask",
        },
    }


class RecentUpload(BaseModel):
    filename: str | None = None
    brand_id: str | None = None
    quarter: str | None = None


class AskRequest(BaseModel):
    question: str
    recent_upload: RecentUpload | None = None


class AskResponse(BaseModel):
    answer: str
    steps: list[dict] | None = None  # For UI: thinking + tool_start/tool_end


@app.post("/upload")
async def upload(file: UploadFile = File(...), _: None = Depends(_optional_api_key)):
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
        extracted = parse_document(path)
    except Exception as e:
        raise HTTPException(422, f"Parse error: {e}")
    extracted_dict = extracted.model_dump()
    extracted_dict["source_path"] = str(path)
    save_extracted(doc_id, extracted_dict, file.filename or path.name)
    text_for_vector = extracted.raw_text or " ".join(extracted.slides) or str(extracted.metrics)
    if text_for_vector:
        try:
            vector_add(doc_id, text_for_vector, {"filename": file.filename, "quarter": extracted.quarter, "brand_id": extracted.brand_id})
        except Exception:
            pass  # Upload still succeeds; vector search may be unavailable
    if extracted.brand_id and extracted.quarter:
        by_brand_quarter = UPLOAD_DIR / extracted.brand_id / extracted.quarter
        by_brand_quarter.mkdir(parents=True, exist_ok=True)
        dest = by_brand_quarter / (file.filename or path.name)
        if dest != path and not dest.exists():
            import shutil
            shutil.copy2(path, dest)
    return {"doc_id": doc_id, "filename": file.filename, "quarter": extracted.quarter, "brand_id": extracted.brand_id}


@app.get("/documents")
def documents(_: None = Depends(_optional_api_key)):
    """List all ingested documents (doc_id, filename, quarter, brand_id)."""
    return {"documents": list_documents()}


@app.get("/documents/{doc_id}")
def get_doc(doc_id: str, _: None = Depends(_optional_api_key)):
    """Get full extracted content for a document."""
    doc = get_extracted(doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


def _safe_segment(s: str) -> str:
    """Allow only alphanumeric, underscore, hyphen for path segments."""
    return "".join(c for c in s if c.isalnum() or c in "_-")


@app.get("/download/deck/{brand_id}/{quarter}")
def download_deck(brand_id: str, quarter: str, _: None = Depends(_optional_api_key)):
    """Download the latest generated QBR PowerPoint for this brand and quarter."""
    bid = _safe_segment(brand_id)
    q = _safe_segment(quarter)
    if not bid or not q:
        raise HTTPException(400, "Invalid brand_id or quarter")
    pptx_dir = OUTPUTS_DIR / "pptx"
    if not pptx_dir.exists():
        raise HTTPException(404, "No reports generated yet")
    candidates = list(pptx_dir.glob(f"{bid}_{q}_*.pptx"))
    if not candidates:
        raise HTTPException(404, f"No deck found for {brand_id} / {quarter}")
    path = max(candidates, key=lambda p: p.stat().st_mtime)
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=path.name,
        headers={"Content-Disposition": f"attachment; filename=\"{path.name}\""},
    )


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, _: None = Depends(_optional_api_key)):
    """Ask the AI agent a question. It can search documents, analyze metrics, and generate QBR reports."""
    from agent.run import run_agent_with_steps
    recent = req.recent_upload.model_dump() if req.recent_upload else None
    answer, steps = run_agent_with_steps(req.question, recent_upload=recent)
    return AskResponse(answer=answer, steps=steps)


def _custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=app.title,
        version="1.0.0",
        description=app.description,
        routes=app.routes,
    )
    # Server URL for GPT Store / connectors (set QBR_PUBLIC_URL when hosting)
    public_url = os.environ.get("QBR_PUBLIC_URL", "").strip()
    if public_url:
        openapi_schema["servers"] = [{"url": public_url.rstrip("/"), "description": "Hosted QBR API"}]
    # Auth scheme so GPT can prompt for API key when QBR_API_KEY is used
    if os.environ.get("QBR_API_KEY", "").strip():
        openapi_schema["components"] = openapi_schema.get("components") or {}
        openapi_schema["components"]["securitySchemes"] = {
            "ApiKeyAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "Authorization",
                "description": "Bearer <your QBR_API_KEY> or use X-API-Key header",
            }
        }
        openapi_schema["security"] = [{"ApiKeyAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = _custom_openapi
