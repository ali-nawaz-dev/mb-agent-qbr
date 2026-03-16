"""
QBR Creator — MCP SSE endpoint (remote transport)

Mounted at /mcp in app/main.py:  app.mount("/mcp", mcp_app)

Exposes:
  GET  /mcp/sse         — SSE stream (Claude connects here)
  POST /mcp/messages/   — Client → server messages

Claude.ai / claude.ai remote MCP setup:
  1. Deploy the FastAPI app publicly (see Dockerfile, .env.example)
  2. Go to claude.ai → Settings → Integrations → Add MCP Server
  3. URL:  https://your-host/mcp/sse
  4. Auth: Bearer <QBR_API_KEY>  (Authorization header)

Auth note:
  When QBR_API_KEY is set in the environment, the SSE endpoint checks the
  Authorization: Bearer <token> header before accepting a connection.
  Set QBR_API_KEY in your deployment environment and pass the same value
  in the Authorization header in Claude's integration settings.
"""
from __future__ import annotations

import json
import os

from mcp.server import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

# ── Optional Bearer-token middleware ──────────────────────────────────────────

class _BearerAuthMiddleware(BaseHTTPMiddleware):
    """Block unauthenticated requests when QBR_API_KEY is configured."""

    def __init__(self, app, api_key: str):
        super().__init__(app)
        self._api_key = api_key

    async def dispatch(self, request: Request, call_next):
        auth = request.headers.get("Authorization", "")
        x_key = request.headers.get("X-API-Key", "")
        token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else x_key.strip()
        if token != self._api_key:
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        return await call_next(request)


# ── FastMCP instance ──────────────────────────────────────────────────────────

_fmcp = FastMCP(
    name="qbr-creator",
    instructions=(
        "You have access to the QBR Creator tools. "
        "Use search_documents to find information in uploaded brand files. "
        "Use analyze_metrics to check available KPI data before generating a report. "
        "Use generate_qbr_report to produce a PowerPoint QBR deck for a brand and quarter. "
        "Use list_s3_folder / load_s3_folder to access brand data stored in S3."
    ),
    # Disable localhost DNS-rebinding protection — this runs as a remote server
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)

# ── Tool definitions ──────────────────────────────────────────────────────────

@_fmcp.tool()
def search_documents(query: str, n_results: int = 10) -> str:
    """Search uploaded brand documents by meaning (semantic search).
    Use for questions about revenue, KPIs, or any content in uploaded files.
    Returns matching text chunks with source document IDs."""
    from agent.tools import search_documents as _search
    results = _search(query, n_results=n_results)
    if not results:
        return "No matching documents found."
    return "\n\n".join(
        f"[{r.get('doc_id', '')}] {r.get('text', '')[:400]}" for r in results
    )


@_fmcp.tool()
def analyze_metrics(brand_id: str = "", quarter: str = "", query: str = "") -> str:
    """Get aggregated metrics for a brand/quarter from the structured store,
    or list all available brand/quarter combinations when brand_id and quarter are empty.
    Always call this before generate_qbr_report to confirm data is available."""
    from agent.tools import analyze_metrics as _analyze
    out = _analyze(brand_id=brand_id, quarter=quarter, query=query)
    return json.dumps(out, indent=2)


@_fmcp.tool()
def generate_qbr_report(brand_id: str, quarter: str, input_path: str = "", output_dir: str = "") -> str:
    """Run the full seven-step QBR pipeline and produce a PowerPoint deck.
    Upload the brand's data file first, then call this tool.
    Returns the download path and report_id for the review workflow."""
    from agent.tools import generate_qbr_report as _gen
    out = _gen(brand_id=brand_id, quarter=quarter, input_path=input_path, output_dir=output_dir)
    if out.get("error"):
        return f"Error: {out['error']}"
    msg = f"Report generated. Download: /download/deck/{brand_id}/{quarter}"
    if out.get("report_id"):
        msg += f". Report ID: {out['report_id']}"
    return msg


@_fmcp.tool()
def list_s3_folder(bucket: str, prefix: str = "") -> str:
    """List CSV and Excel files in an S3 bucket folder.
    Use before load_s3_folder to preview available data."""
    from agent.tools import list_s3_folder as _list
    return json.dumps(_list(bucket=bucket, prefix=prefix), indent=2)


@_fmcp.tool()
def load_s3_folder(bucket: str, prefix: str = "") -> str:
    """Download and index all CSV/Excel files from an S3 folder.
    After loading, use analyze_metrics or generate_qbr_report for any brand/quarter found."""
    from agent.tools import load_s3_folder as _load
    return json.dumps(_load(bucket=bucket, prefix=prefix), indent=2)


@_fmcp.tool()
def get_template_info() -> str:
    """Check where the PowerPoint master template comes from (local file or S3).
    Use when the user asks whether the agent has a master slide for creating reports."""
    from agent.tools import get_template_info as _info
    return json.dumps(_info(), indent=2)


# ── Build the ASGI app ────────────────────────────────────────────────────────

def _build_mcp_app() -> Starlette:
    """Return the SSE Starlette app, optionally wrapped with Bearer auth."""
    base_app: Starlette = _fmcp.sse_app()
    api_key = os.environ.get("QBR_API_KEY", "").strip()
    if api_key:
        base_app.add_middleware(_BearerAuthMiddleware, api_key=api_key)
    return base_app


mcp_app = _build_mcp_app()
