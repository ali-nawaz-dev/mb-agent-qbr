"""
QBR AI Agent – FastAPI app.

Endpoints:
- GET / – chat UI
- GET /api – API info
- GET /health – health check (used by GPT Store and deployment platforms)
- POST /upload – upload document (via app.api.upload_routes)
- POST /ask – ask agent (via app.api.query_routes)
- GET /documents, GET /documents/{doc_id} – list/get docs (via app.api.query_routes)
- GET /download/deck/{brand_id}/{quarter} – download deck (via app.api.report_routes)
- GET /mcp/sse – Claude MCP server over SSE (via app.api.mcp_routes)

For GPT Store / connectors: use OpenAPI at /openapi.json. Optional auth via QBR_API_KEY.
For Claude MCP: use /mcp/sse (SSE transport) or run mcp_server.py locally (stdio transport).
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.api import api_router


class NgrokSkipBrowserWarning(BaseHTTPMiddleware):
    """Add ngrok-skip-browser-warning header to all responses.
    This bypasses the ngrok interstitial page that blocks external visitors
    on the free plan — so anyone with the link can access the app directly."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["ngrok-skip-browser-warning"] = "true"
        return response

# Load .env for API keys
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(
    title="QBR AI Agent",
    description=(
        "Upload quarterly brand data, ask questions, and generate QBR PowerPoint reports. "
        "Supports GPT Store Custom Actions, Claude MCP (SSE + stdio), and HTTP connectors "
        "(Zapier, n8n, Make). Use /openapi.json to import into GPT Store. "
        "Use /mcp/sse for Claude MCP remote integration."
    ),
)

_STATIC_DIR = Path(__file__).resolve().parent / "static"

# Bypass ngrok browser interstitial for all visitors
app.add_middleware(NgrokSkipBrowserWarning)

# Core API routes (upload, query, report)
app.include_router(api_router)

# Claude MCP SSE endpoint – mount at /mcp
try:
    from app.api.mcp_routes import mcp_app
    app.mount("/mcp", mcp_app)
except Exception:
    pass


@app.get("/health")
def health():
    """Health check — returns 200 OK. Used by GPT Store validation and deployment platforms."""
    return {"status": "ok"}


@app.get("/")
def index():
    """Serve the chat UI (agent interface)."""
    index_html = _STATIC_DIR / "index.html"
    if not index_html.exists():
        return {"name": "QBR AI Agent", "docs": "/docs", "endpoints": {"upload": "POST /upload", "documents": "GET /documents", "ask": "POST /ask"}}
    return FileResponse(
        index_html,
        media_type="text/html",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
        },
    )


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
