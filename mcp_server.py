"""
QBR Creator — MCP Server (stdio transport)

Run this as a local process; Claude Desktop connects via stdio.
Add to ~/.claude_desktop_config.json:

{
  "mcpServers": {
    "qbr-creator": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["/absolute/path/to/mcp_server.py"],
      "env": {
        "OPENAI_API_KEY": "sk-...",
        "PYTHONPATH": "/absolute/path/to/project"
      }
    }
  }
}

Restart Claude Desktop after editing the config. The QBR tools will appear
in the tools panel (hammer icon) when you start a new conversation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure project root is on the path when run directly
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(_PROJECT_ROOT / ".env")

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    CallToolRequest,
    CallToolResult,
    ListToolsRequest,
    ListToolsResult,
)

# ── Tool registry ──────────────────────────────────────────────────────────────

TOOLS: list[Tool] = [
    Tool(
        name="search_documents",
        description=(
            "Search uploaded brand documents by meaning (semantic search). "
            "Use for questions about revenue, growth, KPIs, or any content in uploaded files. "
            "Returns matching text chunks with their source document IDs."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query, e.g. 'revenue growth Q4'"},
                "n_results": {"type": "integer", "description": "Max results to return (default 10)", "default": 10},
            },
            "required": ["query"],
        },
    ),
    Tool(
        name="analyze_metrics",
        description=(
            "Get aggregated metrics for a specific brand and quarter from the structured store, "
            "or list all available brand/quarter combinations if brand_id and quarter are omitted. "
            "Always call this before generate_qbr_report to confirm data is available."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "brand_id": {"type": "string", "description": "Brand identifier, e.g. 'BRAND123'"},
                "quarter": {"type": "string", "description": "Quarter label, e.g. '2024Q4'"},
                "query": {"type": "string", "description": "Optional context hint for the query"},
            },
        },
    ),
    Tool(
        name="generate_qbr_report",
        description=(
            "Run the full seven-step QBR pipeline for a brand and quarter and produce a PowerPoint deck. "
            "Upload the brand's data file first (or ensure it has been uploaded), then call this tool. "
            "Returns the deck download path and a report_id for the review workflow."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "brand_id": {"type": "string", "description": "Brand identifier, e.g. 'BRAND123'"},
                "quarter": {"type": "string", "description": "Quarter label, e.g. '2024Q4'"},
                "input_path": {"type": "string", "description": "Optional explicit path to a CSV/Excel file. Leave empty to auto-resolve."},
                "output_dir": {"type": "string", "description": "Optional output directory. Defaults to outputs/."},
            },
            "required": ["brand_id", "quarter"],
        },
    ),
    Tool(
        name="list_s3_folder",
        description=(
            "List CSV and Excel files available in an S3 bucket folder. "
            "Use before load_s3_folder to preview what data is available."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "bucket": {"type": "string", "description": "S3 bucket name"},
                "prefix": {"type": "string", "description": "Folder prefix, e.g. 'reports/2024Q4'", "default": ""},
            },
            "required": ["bucket"],
        },
    ),
    Tool(
        name="load_s3_folder",
        description=(
            "Download and index all CSV/Excel files from an S3 folder. "
            "After loading, use analyze_metrics or generate_qbr_report for any brand/quarter found in the files."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "bucket": {"type": "string", "description": "S3 bucket name"},
                "prefix": {"type": "string", "description": "Folder prefix, e.g. 'data/2024Q4'", "default": ""},
            },
            "required": ["bucket"],
        },
    ),
    Tool(
        name="get_template_info",
        description=(
            "Check where the PowerPoint master template comes from (local file or S3). "
            "Use when the user asks whether the agent has a master slide for creating reports."
        ),
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
]

# ── Handler ───────────────────────────────────────────────────────────────────

def _call_tool(name: str, arguments: dict) -> str:
    from agent.tools import (
        analyze_metrics,
        generate_qbr_report as _gen_qbr,
        get_template_info,
        list_s3_folder,
        load_s3_folder,
        search_documents,
    )

    if name == "search_documents":
        result = search_documents(
            query=arguments["query"],
            n_results=arguments.get("n_results", 10),
        )
        if not result:
            return "No matching documents found."
        return "\n\n".join(
            f"[{r.get('doc_id', '')}] {r.get('text', '')[:400]}" for r in result
        )

    if name == "analyze_metrics":
        out = analyze_metrics(
            brand_id=arguments.get("brand_id", ""),
            quarter=arguments.get("quarter", ""),
            query=arguments.get("query", ""),
        )
        return json.dumps(out, indent=2)

    if name == "generate_qbr_report":
        out = _gen_qbr(
            brand_id=arguments["brand_id"],
            quarter=arguments["quarter"],
            input_path=arguments.get("input_path", ""),
            output_dir=arguments.get("output_dir", ""),
        )
        if out.get("error"):
            return f"Error: {out['error']}"
        msg = f"Report generated. Download: /download/deck/{arguments['brand_id']}/{arguments['quarter']}"
        if out.get("report_id"):
            msg += f". Report ID: {out['report_id']}"
        return msg

    if name == "list_s3_folder":
        out = list_s3_folder(
            bucket=arguments["bucket"],
            prefix=arguments.get("prefix", ""),
        )
        return json.dumps(out, indent=2)

    if name == "load_s3_folder":
        out = load_s3_folder(
            bucket=arguments["bucket"],
            prefix=arguments.get("prefix", ""),
        )
        return json.dumps(out, indent=2)

    if name == "get_template_info":
        out = get_template_info()
        return json.dumps(out, indent=2)

    return f"Unknown tool: {name}"


# ── MCP Server ────────────────────────────────────────────────────────────────

server = Server("qbr-creator")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return TOOLS


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        result = _call_tool(name, arguments)
    except Exception as exc:
        result = f"Tool error ({name}): {exc}"
    return [TextContent(type="text", text=result)]


# ── Entry point ───────────────────────────────────────────────────────────────

async def _main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(_main())
