"""
QBR AI Agent – FastAPI app.

Endpoints:
- GET / – chat UI
- GET /api – API info
- POST /upload – upload document (via app.api.upload_routes)
- POST /ask – ask agent (via app.api.query_routes)
- GET /documents, GET /documents/{doc_id} – list/get docs (via app.api.query_routes)
- GET /download/deck/{brand_id}/{quarter} – download deck (via app.api.report_routes)

For GPT Store / connectors: use OpenAPI at /openapi.json. Optional auth via QBR_API_KEY.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse

from app.api import api_router

# Load .env for API keys
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(
    title="QBR AI Agent",
    description="Upload documents, ask questions, generate QBR reports. Use with GPT Store Actions or any HTTP connector.",
)

_STATIC_DIR = Path(__file__).resolve().parent / "static"

# Include API routes (upload, query, report)
app.include_router(api_router)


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
            "download_deck": "GET /download/deck/{brand_id}/{quarter}",
            "reports_pending": "GET /reports/pending",
            "report_review": "POST /reports/{id}/approve, /deny, /send",
            "send_log": "GET /reports/send-log",
        },
    }


def _custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=app.title,
        version="1.0.0",
        description=app.description,
        routes=app.routes,
    )
    public_url = os.environ.get("QBR_PUBLIC_URL", "").strip()
    if public_url:
        openapi_schema["servers"] = [{"url": public_url.rstrip("/"), "description": "Hosted QBR API"}]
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
