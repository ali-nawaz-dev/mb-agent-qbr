#!/usr/bin/env python3
"""
push_to_notion.py — QBR-705 helper
Pushes the full product-roadmap-epics-and-stories.md to Notion as a
structured page with toggles, callouts, tables, and dividers.

Usage:
    python tools/push_to_notion.py \
        --token  secret_xxxxxxxxxxxxxxx \
        --parent 31f4523551a5800784b2e2e53afc7e34

Arguments:
    --token   Notion internal integration token  (NOTION_API_KEY env var also works)
    --parent  ID of the Notion page/database to create the child page inside.
              The integration must be shared with that page.

Get a token at: https://www.notion.so/my-integrations
Share the parent page with the integration before running.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from typing import Any

try:
    import requests
except ImportError:
    print("Missing 'requests'. Run:  pip install requests")
    sys.exit(1)

NOTION_VERSION = "2022-06-28"
API_BASE = "https://api.notion.com/v1"

# ---------------------------------------------------------------------------
# Colour palette for epics
# ---------------------------------------------------------------------------
EPIC_COLORS = [
    "blue", "purple", "pink", "red", "orange",
    "yellow", "green", "gray", "brown", "default",
]


# ---------------------------------------------------------------------------
# Notion block builders
# ---------------------------------------------------------------------------

def _rich(text: str, bold: bool = False, italic: bool = False,
          code: bool = False, color: str = "default") -> dict:
    annotations: dict[str, Any] = {
        "bold": bold, "italic": italic, "strikethrough": False,
        "underline": False, "code": code, "color": color,
    }
    return {"type": "text", "text": {"content": text}, "annotations": annotations}


def _inline_parse(text: str) -> list[dict]:
    """Very lightweight inline markdown → rich-text conversion."""
    parts: list[dict] = []
    i = 0
    while i < len(text):
        # **bold**
        m = re.match(r"\*\*(.+?)\*\*", text[i:])
        if m:
            parts.append(_rich(m.group(1), bold=True))
            i += m.end()
            continue
        # *italic*
        m = re.match(r"\*(.+?)\*", text[i:])
        if m:
            parts.append(_rich(m.group(1), italic=True))
            i += m.end()
            continue
        # `code`
        m = re.match(r"`([^`]+)`", text[i:])
        if m:
            parts.append(_rich(m.group(1), code=True))
            i += m.end()
            continue
        # plain text until next special char
        j = i + 1
        while j < len(text) and text[j] not in ("*", "`"):
            j += 1
        parts.append(_rich(text[i:j]))
        i = j
    return parts or [_rich(text)]


def heading1(text: str) -> dict:
    return {"object": "block", "type": "heading_1",
            "heading_1": {"rich_text": _inline_parse(text)}}


def heading2(text: str) -> dict:
    return {"object": "block", "type": "heading_2",
            "heading_2": {"rich_text": _inline_parse(text)}}


def heading3(text: str, color: str = "default") -> dict:
    return {"object": "block", "type": "heading_3",
            "heading_3": {"rich_text": _inline_parse(text), "color": color}}


def paragraph(text: str) -> dict:
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": _inline_parse(text)}}


def divider() -> dict:
    return {"object": "block", "type": "divider", "divider": {}}


def callout(text: str, emoji: str = "📌", color: str = "blue_background") -> dict:
    return {
        "object": "block", "type": "callout",
        "callout": {
            "rich_text": _inline_parse(text),
            "icon": {"type": "emoji", "emoji": emoji},
            "color": color,
        },
    }


def bulleted(text: str) -> dict:
    return {"object": "block", "type": "bulleted_list_item",
            "bulleted_list_item": {"rich_text": _inline_parse(text)}}


def todo(text: str, checked: bool = False) -> dict:
    return {
        "object": "block", "type": "to_do",
        "to_do": {"rich_text": _inline_parse(text), "checked": checked},
    }


def quote(text: str) -> dict:
    return {"object": "block", "type": "quote",
            "quote": {"rich_text": _inline_parse(text)}}


def table_of_contents() -> dict:
    return {"object": "block", "type": "table_of_contents",
            "table_of_contents": {"color": "default"}}


def toggle(summary: str, children: list[dict], color: str = "default") -> dict:
    """Toggle block (max 100 children; caller must split if needed)."""
    return {
        "object": "block", "type": "toggle",
        "toggle": {
            "rich_text": _inline_parse(summary),
            "color": color,
            "children": children[:100],
        },
    }


def _table_row(cells: list[str], header: bool = False) -> dict:
    return {
        "object": "block", "type": "table_row",
        "table_row": {
            "cells": [
                [{"type": "text", "text": {"content": c},
                  "annotations": {"bold": header, "italic": False,
                                  "strikethrough": False, "underline": False,
                                  "code": False, "color": "default"}}]
                for c in cells
            ]
        },
    }


def table(headers: list[str], rows: list[list[str]]) -> dict:
    """Notion table block (header row included as first child)."""
    children = [_table_row(headers, header=True)]
    children += [_table_row(r) for r in rows]
    return {
        "object": "block", "type": "table",
        "table": {
            "table_width": len(headers),
            "has_column_header": True,
            "has_row_header": False,
            "children": children,
        },
    }


# ---------------------------------------------------------------------------
# Full page content builder
# ---------------------------------------------------------------------------

def build_page_blocks() -> list[dict]:  # noqa: C901
    blocks: list[dict] = []

    # ── Header ──────────────────────────────────────────────────────────────
    blocks.append(callout(
        "Living Document · Last updated: 2026-03-17 · Owner: Sheikh Ali",
        emoji="📋",
        color="blue_background",
    ))
    blocks.append(table_of_contents())
    blocks.append(divider())

    # ── Product Vision ───────────────────────────────────────────────────────
    blocks.append(heading1("🎯 Product Vision"))
    blocks.append(paragraph(
        "QBR Creator is an AI-powered Business Analyst Agent that transforms quarterly "
        "brand data into fully formatted, client-ready Quarterly Business Review PowerPoint "
        "decks. It combines a deterministic 7-step pipeline (ingest → quality → insights → "
        "trends → narrative → deck → log) with a conversational LangGraph agent, enabling "
        "account managers to ask natural-language questions, generate reports, and deliver "
        "them to clients — all from a single chat interface."
    ))
    blocks.append(divider())

    # ── Current State ────────────────────────────────────────────────────────
    blocks.append(heading1("📊 Current State (Sprint 0 — March 2026)"))
    blocks.append(table(
        ["Component", "Status"],
        [
            ["FastAPI app + chat UI", "✅ Live"],
            ["7-step QBR pipeline (ingest → deck → log)", "✅ Live"],
            ["LangGraph agent with 7 tools", "✅ Live"],
            ["Multi-format parsers (CSV, Excel, PPT, PDF, TXT)", "✅ Live"],
            ["ChromaDB vector store", "✅ Live"],
            ["File-based structured store", "✅ Live"],
            ["Report review workflow (approve/deny/send)", "✅ Live"],
            ["Claude MCP (stdio + SSE)", "✅ Live"],
            ["GPT Store Custom Actions", "✅ Live"],
            ["Dockerfile + deployment docs", "✅ Live"],
            ["PostgreSQL structured store", "❌ Not started"],
            ["S3 artifact storage", "❌ Not started"],
            ["Background workers (Celery/Redis)", "❌ Not started"],
            ["JWT auth + user management", "❌ Not started"],
            ["Agent memory (conversation + past QBRs)", "❌ Not started"],
            ["PDF export", "❌ Not started"],
            ["Real-time pipeline progress (SSE)", "❌ Not started"],
            ["Email/Slack notifications", "❌ Not started"],
            ["CI/CD pipeline", "❌ Not started"],
        ],
    ))
    blocks.append(divider())

    # ── Release Phases ───────────────────────────────────────────────────────
    blocks.append(heading1("🚀 Release Phases"))
    blocks.append(table(
        ["Phase", "Label", "Goal", "Target"],
        [
            ["Phase 1", "mvp", "Core pipeline + agent + chat UI", "✅ Done"],
            ["Phase 2", "agent-v2", "Memory, PDF export, review UI", "Sprint 1–3"],
            ["Phase 3", "scale", "PostgreSQL, S3, workers, auth", "Sprint 4–6"],
            ["Phase 4", "product", "Integrations, dashboard, CI/CD", "Sprint 7–9"],
        ],
    ))
    blocks.append(divider())

    # ── Phase 1 Retrospective ────────────────────────────────────────────────
    blocks.append(heading1("🏁 Phase 1 Retrospective — What Was Actually Built"))
    blocks.append(callout(
        "Phase 1 is complete. Total investment: ~255 hours across 22 tickets in 3 sub-epics. "
        "57 files · 6,529 lines of code. A full AI product built from scratch.",
        emoji="🏁",
        color="green_background",
    ))

    # P1 summary table
    blocks.append(table(
        ["Sub-Epic", "Description", "Files", "Lines", "Hours"],
        [
            ["QBR-E0A", "Core 7-step pipeline", "12", "1,708", "103h"],
            ["QBR-E0B", "Agent, API & store layer", "30", "~2,700", "82h"],
            ["QBR-E0C", "UI, integrations & docs", "15+", "~2,100", "70h"],
            ["Phase 1 Total", "57 files · 6,529 lines", "57", "6,529", "255h"],
        ],
    ))
    blocks.append(divider())

    # P1 sub-epic: E0A
    blocks.append(heading2("📦 QBR-E0A — Core 7-Step Pipeline  (103h)"))
    blocks.append(callout(
        "qbr_agent/ · 12 files · 1,708 lines. Pure Python, no external API dependencies for steps 1, 2, 6, 7.",
        emoji="⚙️", color="gray_background",
    ))

    p1_e0a = [
        ("P1-01", "Data models & config foundation", "10h",
         "qbr_agent/models.py (201 lines), config/*.yaml (4 files, 164 lines)",
         "Full Pydantic domain model: KPIRecord, Brand, Insight, DeckModel, GenerationConfig, DataQualityIssue. "
         "4 YAML configs: ai_config, field_mapping, qbr_outline, baseline_kpis.",
         "Designing the data contracts the entire system depends on requires iteration — wrong models early means refactors everywhere."),
        ("P1-02", "Step 1: Data ingestion & field mapping", "10h",
         "qbr_agent/ingest.py (141 lines), config/field_mapping.yaml",
         "Config-driven field normalization: raw CSV/Excel column names → internal KPIRecord schema. "
         "Deduplication, type casting, period detection (month/quarter/year). Handles alias columns.",
         "Real-world data exports have inconsistent column names, mixed types, and unexpected nulls. Always takes longer than it looks."),
        ("P1-03", "Step 2: Data quality checks", "6h",
         "Part of qbr_agent/pipeline.py, qbr_agent/models.py (DataQualityIssue)",
         "Statistical anomaly detection: missing values, zero-value sequences, threshold breaches, sudden QoQ drops >40%. "
         "DQ issues passed to Step 3 AI for interpretation.",
         "Threshold tuning + edge cases (e.g. new brand with no prior quarter looks like 100% drop — actually valid)."),
        ("P1-04", "Step 3: AI reasoning adapter (multi-provider + dev fallback)", "24h",
         "qbr_agent/reasoning_adapter.py (282 lines)",
         "OpenAI, Anthropic, AWS Bedrock (Converse API) + dev fallback (template insights, no LLM cost). "
         "Prompt engineering for metric selection + insight generation. JSON parsing with regex fallback.",
         "Hardest ticket in Phase 1. Prompt iterated ~8 times. Bedrock has different request/response shape. "
         "JSON parsing from LLM output is fragile — had to add regex fallback + schema validation."),
        ("P1-05", "Step 4: Historical comparison & trend analysis", "14h",
         "qbr_agent/trend_views.py (129), history_service.py (64), snapshot_store.py (200 lines)",
         "KPI snapshot persistence per brand/quarter. QoQ and MoM delta calculation across 4 prior quarters. "
         "Trend view construction: series, QoQ change, callout flags (spike/drop/flat/new).",
         "Requires careful handling of missing prior quarters, definition changes, and correct period alignment."),
        ("P1-06", "Step 5: Narrative drafting", "8h",
         "qbr_agent/narrative_prompts.py (81 lines), Step 5 in pipeline.py",
         "Prompt construction from structured insights + trend data. Executive summary (3–5 sentences). "
         "Slide-level commentary per section. Tone guidance: business-appropriate, no jargon.",
         "Getting the LLM to produce business-ready prose rather than robotic lists took several iterations."),
        ("P1-07", "Step 6: PPTX assembly (deck assembler)", "16h",
         "qbr_agent/deck_assembler.py (144 lines)",
         "python-pptx integration with master .potx template. Layout-aware slide assembly. "
         "Chart rendering: line charts, bar charts. Table insertion. Fallback to blank Presentation() when no master.",
         "python-pptx is notoriously difficult. Layout slots don't always map where expected. "
         "Charts require specific data structures. Template compatibility varies by PowerPoint version."),
        ("P1-08", "Step 7: Insights log generation", "5h",
         "qbr_agent/insights_log.py (61 lines)",
         "Dual output: structured JSON + CSV. Fields: metric, observation, trend direction, QoQ delta, "
         "confidence, slide placement. Log appended (not overwritten) for historical audit trail.",
         "Schema design for auditability took thought. Must match format expected by Streamlit dashboard and /insights API."),
        ("P1-09", "Pipeline orchestration & CLI", "10h",
         "qbr_agent/pipeline.py (317 lines), qbr_agent/main.py (68 lines)",
         "Full 7-step pipeline with step-level error isolation. GenerationConfig as single config object. "
         "CLI via argparse: --brand-id, --quarter, --input, --output-dir, --snapshot-dir, --history-horizon.",
         "Wiring 7 independent steps cleanly with proper data flow between each step required careful design."),
    ]

    for pid, title, hours, files, what, why in p1_e0a:
        blocks.append(toggle(
            f"{pid} · {title}  [{hours}] ✅",
            children=[
                callout(f"📁 Files: {files}", emoji="📁", color="gray_background"),
                heading3("What was built"),
                paragraph(what),
                heading3("Why it took " + hours),
                paragraph(why),
            ],
            color="gray_background",
        ))
    blocks.append(callout("QBR-E0A total: 103h", emoji="📊", color="gray_background"))
    blocks.append(divider())

    # P1 sub-epic: E0B
    blocks.append(heading2("🔧 QBR-E0B — Agent, API & Store Layer  (82h)"))
    blocks.append(callout(
        "agent/, parsers/, store/, app/ · ~30 files · ~2,700 lines",
        emoji="🔧", color="gray_background",
    ))

    p1_e0b = [
        ("P1-10", "Multi-format document parsers (5 formats)", "14h",
         "parsers/ (8 files, 351 lines total)",
         "CSV (pandas), Excel (openpyxl/pandas), PPT (python-pptx slide text), PDF (pdfplumber), TXT. "
         "Common output: ExtractedDocument. Auto-detection of brand_id/quarter from column values or filename pattern.",
         "Each parser has its own failure modes. PDF text extraction requires handling multi-column layouts. "
         "Excel needs to handle merged cells and header rows at different positions."),
        ("P1-11", "Structured store (JSON index + report state)", "10h",
         "store/structured.py (78), store/report_state.py (114), store/report_review.py (158 lines)",
         "documents.json index, get_metrics_for_brand_quarter(), list_documents(), save_extracted(). "
         "Report lifecycle state: draft → pending_review → approved → denied → sent. Full review store with send log.",
         "Three interlocking stores with concurrent-safe file writes, backward-compatible schema evolution, "
         "and a non-trivial state machine."),
        ("P1-12", "ChromaDB vector store", "8h",
         "store/vector_store.py (94 lines)",
         "PersistentClient with data_store/chroma/ persistence. add_document() with text chunking + metadata. "
         "search_documents() cosine similarity query. Default embeddings or OpenAI embeddings when key is set.",
         "ChromaDB's API changed across versions. Embedding fallback logic required testing with and without OpenAI keys."),
        ("P1-13", "S3 client", "4h",
         "store/s3_client.py (41 lines)",
         "list_s3_folder(): list CSV/Excel in S3 bucket/prefix. load_s3_folder(): download + ingest each file. "
         "IAM-compatible (no hardcoded credentials; falls back to environment/instance profile).",
         "Straightforward but requires real AWS testing and pagination handling for large prefixes."),
        ("P1-14", "LangGraph agent (7 tools + graph)", "20h",
         "agent/graph.py (132), agent/run.py (85), agent/tools.py (199 lines)",
         "StateGraph with AgentState, ToolNode, conditional routing (_should_continue). "
         "7 tools: search_docs, get_metrics, chart_summary, run_qbr_report, get_master_slide_info, list_s3, load_s3. "
         "Multi-provider LLM. run_agent_with_steps() returns (answer, steps) for UI display.",
         "LangGraph requires understanding its state machine model. Tool registration, ToolNode integration, "
         "conditional edge routing took several debugging cycles. Getting the agent to correctly choose "
         "run_qbr_report vs search_docs required prompt tuning."),
        ("P1-15", "FastAPI application shell", "12h",
         "app/main.py (138), app/api/__init__.py, app/dependencies.py (30), app/settings.py, app/template_resolver.py (58 lines)",
         "Router composition. Optional API key auth (Bearer + X-API-Key). Custom OpenAPI schema with QBR_PUBLIC_URL injection. "
         "Ngrok skip-browser-warning middleware. template_resolver.py: locate master .potx from local or S3.",
         "Auth middleware, custom OpenAPI generation, and environment-aware URL injection all have edge cases "
         "that required testing in deployment-like conditions."),
        ("P1-16", "Report API routes (upload, ask, download, review)", "14h",
         "app/api/report_routes.py (264), app/api/query_routes.py (50), app/api/upload_routes.py (116 lines)",
         "POST /upload, POST /ask, GET /documents, GET /download/deck, GET /deck/link, GET /insights, "
         "full review workflow (approve/deny/send/history/bulk), POST /ingest, GPT Action aliases.",
         "15+ endpoints, each with input validation, error handling, and auth. "
         "FileResponse streaming with correct Content-Disposition headers is non-trivial. "
         "Review workflow routes required careful coordination with the report state store."),
    ]

    for pid, title, hours, files, what, why in p1_e0b:
        blocks.append(toggle(
            f"{pid} · {title}  [{hours}] ✅",
            children=[
                callout(f"📁 Files: {files}", emoji="📁", color="gray_background"),
                heading3("What was built"),
                paragraph(what),
                heading3("Why it took " + hours),
                paragraph(why),
            ],
            color="gray_background",
        ))
    blocks.append(callout("QBR-E0B total: 82h", emoji="📊", color="gray_background"))
    blocks.append(divider())

    # P1 sub-epic: E0C
    blocks.append(heading2("🎨 QBR-E0C — UI, Integrations & Docs  (70h)"))
    blocks.append(callout(
        "app/static/, MCP, GPT Store, dashboard, Docker, docs",
        emoji="🎨", color="gray_background",
    ))

    p1_e0c = [
        ("P1-17", "Chat UI (index.html)", "20h",
         "app/static/index.html (1,017 lines) — vanilla HTML/CSS/JS, no framework",
         "Drag-and-drop file upload with progress + column preview table. Message bubbles with markdown-lite rendering. "
         "'Thinking' steps display: tool_start → tool_end → answer with per-tool icons. "
         "Insight cards after QBR generation. Download link inline. Session management.",
         "A production-quality chat UI in pure JS is significantly more work than it looks. "
         "Async file upload with XHR, real-time step streaming, markdown rendering, insight card components — "
         "each piece requires careful state management without a framework."),
        ("P1-18", "Claude MCP integration (stdio + SSE transports)", "12h",
         "app/api/mcp_routes.py (144 lines), mcp_server.py, docs/gpt-store-and-claude-mcp-setup.md",
         "SSE transport (/mcp/sse): FastMCP mounted as Starlette sub-app. stdio transport (mcp_server.py) for Claude Desktop. "
         "Transport security: Authorization Bearer check. 6 MCP tools exposed. Full setup guide.",
         "The MCP SDK was relatively new. SSE transport required understanding the Starlette sub-app mounting "
         "pattern and session handling. Auth middleware for streaming SSE connections differs from regular HTTP auth."),
        ("P1-19", "GPT Store Custom Actions", "8h",
         "OpenAPI schema in app/main.py, docs/gpt-store-and-claude-mcp-setup.md",
         "OpenAPI schema auto-generated with GPT-compatible descriptions. QBR_PUBLIC_URL injection into servers[]. "
         "POST /upload/text and /upload/base64: GPT-friendly upload without multipart. "
         "JSON body aliases for the many shapes GPT sends. Full system instructions for the GPT config.",
         "Testing with real ChatGPT Actions revealed edge cases — GPT sends unexpected JSON key names, "
         "doesn't support multipart, and sometimes adds padding to base64."),
        ("P1-20", "Streamlit overview dashboard", "10h",
         "dashboard/overview.py (345 lines)",
         "Template governance tab, ingestion metrics, trend views, execution tab (run pipeline from UI with live logs), "
         "insights log viewer. Multi-tab layout with session state.",
         "Streamlit requires careful session state handling for multi-tab layouts. "
         "Connecting to file-based stores required understanding all path conventions."),
        ("P1-21", "Docker + deployment infrastructure", "8h",
         "Dockerfile, .env.example, deployment docs",
         "Multi-stage Dockerfile with Python 3.13, non-root user. .env.example with all env vars documented. "
         "Health check endpoint. Deployment guides for Fly.io, Railway, Render.",
         "Docker + Python packaging edge cases: chromadb native deps, pdfplumber system deps, "
         "PYTHONPATH for the module structure, and validating the health check flow on each platform."),
        ("P1-22", "System documentation (10+ docs)", "12h",
         "docs/ (10+ markdown files, ~3,000 lines), README.md",
         "system-architecture.md (C4 diagrams), workflow-seven-steps.md, qbr-ai-agent-rebuild.md, "
         "qbr-ai-agent-restructure-review.md, agent-tool-definitions.md, database-schema.md, "
         "architecture-aws-lambda.md, GPT Store + MCP setup guides, README.md quick start.",
         "Good documentation takes as long as writing good code. Mermaid diagrams, accurate cross-references, "
         "and making the README genuinely useful all take real time."),
    ]

    for pid, title, hours, files, what, why in p1_e0c:
        blocks.append(toggle(
            f"{pid} · {title}  [{hours}] ✅",
            children=[
                callout(f"📁 Files: {files}", emoji="📁", color="gray_background"),
                heading3("What was built"),
                paragraph(what),
                heading3("Why it took " + hours),
                paragraph(why),
            ],
            color="gray_background",
        ))
    blocks.append(callout("QBR-E0C total: 70h", emoji="📊", color="gray_background"))
    blocks.append(divider())

    # Phase 1 ROI callout
    blocks.append(callout(
        "💡 ROI: 20 brands × 4h saved per QBR = 80h saved per quarter. "
        "Phase 1's 255h investment pays back in ~3 quarters. After that it's pure leverage.\n\n"
        "255h at $100/hr = $25,500 of custom software. "
        "A comparable SaaS tool would cost $30k+/year in licensing — and you don't own it.",
        emoji="💡",
        color="yellow_background",
    ))
    blocks.append(divider())

    # ── Epics ────────────────────────────────────────────────────────────────
    epics = [
        {
            "id": "QBR-E1",
            "title": "Data Ingestion & Parsing",
            "emoji": "📥",
            "color": "blue_background",
            "goal": "Make the ingestion pipeline robust across all supported file formats with unified schema, validation feedback, and batch upload support.",
            "phase": "2", "priority": "High", "labels": "ingestion, backend",
            "stories": [
                {
                    "id": "QBR-101", "title": "Multi-sheet Excel ingestion with auto-sheet detection",
                    "type": "Story", "points": 3, "hours": "5h", "phase": "2",
                    "story": "As an account manager, I want to upload a multi-sheet Excel workbook so the system automatically identifies which sheet contains the quarterly metrics data.",
                    "ac": [
                        "Parser inspects all sheets and scores each against known KPI column names from field_mapping.yaml",
                        "Highest-scoring sheet is selected automatically; others are ignored unless explicitly named",
                        "If no sheet scores above threshold, return a 400 with the list of sheet names so the user can choose",
                        "Extracted metrics retain the sheet name in metadata",
                        "Unit test: test_excel_multisheet_auto_detect.py",
                    ],
                    "branch": "story/QBR-101-excel-multisheet-autodetect",
                    "files": "parsers/excel_parser.py, config/field_mapping.yaml",
                },
                {
                    "id": "QBR-102", "title": "PDF table extraction for metrics data",
                    "type": "Story", "points": 5, "hours": "10h", "phase": "2",
                    "story": "As an account manager, I want to upload a PDF performance report and have the system extract the metrics tables so I don't need to manually copy data into a CSV.",
                    "ac": [
                        "pdfplumber extracts all tables from the PDF",
                        "Each table is scored against KPI column names; best-matching table is used",
                        "Extracted rows are normalized through field_mapping.yaml same as CSV",
                        "Non-table text is stored as document text for vector search",
                        "Returns error message if no table with recognized KPI columns is found",
                        "Unit test: test_pdf_table_extraction.py",
                    ],
                    "branch": "story/QBR-102-pdf-table-extraction",
                    "files": "parsers/pdf_parser.py",
                },
                {
                    "id": "QBR-103", "title": "Ingestion pipeline unified schema v2",
                    "type": "Story", "points": 3, "hours": "10h", "phase": "2",
                    "story": "As a developer, I want all parsers to produce a validated ExtractedDocumentV2 with a common schema so downstream pipeline steps consume a single format.",
                    "ac": [
                        "parsers/schemas.py defines ExtractedDocumentV2 with required fields",
                        "All parsers upgraded to emit ExtractedDocumentV2",
                        "ingestion_pipeline.py validates schema before persisting",
                        "Backward-compat shim for existing ExtractedDocument consumers",
                        "Unit test: test_schema_v2_validation.py",
                    ],
                    "branch": "story/QBR-103-schema-v2-unified",
                    "files": "parsers/schemas.py, parsers/ingestion_pipeline.py",
                },
                {
                    "id": "QBR-104", "title": "Ingestion error handling & user-facing validation feedback",
                    "type": "Story", "points": 2, "hours": "5h", "phase": "2",
                    "story": "As an account manager, I want to receive clear, actionable error messages when an upload fails so I know exactly what to fix.",
                    "ac": [
                        "Upload endpoint returns structured error body: { error, user_message, hint, detected_columns }",
                        "Parser exceptions are caught and translated to user-friendly messages",
                        "Missing required columns list is included in the response",
                        "HTTP 400 for validation errors, 422 for schema errors, 500 only for true server faults",
                        "Integration test: test_upload_validation_errors.py",
                    ],
                    "branch": "story/QBR-104-ingestion-error-handling",
                    "files": "app/api/upload_routes.py, parsers/ingestion_pipeline.py",
                },
                {
                    "id": "QBR-105", "title": "Batch upload endpoint (multiple files in one request)",
                    "type": "Story", "points": 3, "hours": "6h", "phase": "2",
                    "story": "As an account manager managing multiple brands, I want to upload several data files at once and get back a summary of what was ingested.",
                    "ac": [
                        "POST /upload/batch accepts multipart/form-data with multiple file fields (up to 20)",
                        "Each file is parsed and indexed independently; results returned as array",
                        "Partial success allowed: failures reported per-file without failing the whole batch",
                        "Total brand/quarters ingested summarized in response body",
                        "Integration test: test_batch_upload.py",
                    ],
                    "branch": "story/QBR-105-batch-upload",
                    "files": "app/api/upload_routes.py",
                },
            ],
        },
        {
            "id": "QBR-E2",
            "title": "AI Reasoning Engine",
            "emoji": "🧠",
            "color": "purple_background",
            "goal": "Improve the quality, configurability, and cost-efficiency of AI inference in Steps 2–5 of the pipeline.",
            "phase": "2", "priority": "High", "labels": "ai, pipeline",
            "stories": [
                {
                    "id": "QBR-201", "title": "Multi-model routing: OpenAI / Anthropic / Bedrock via env switch",
                    "type": "Story", "points": 3, "hours": "10h", "phase": "2",
                    "story": "As a developer, I want to switch the reasoning model between OpenAI, Anthropic, and AWS Bedrock using a single environment variable.",
                    "ac": [
                        "config/ai_config.yaml supports: provider: openai | anthropic | bedrock, model_id, max_tokens, temperature",
                        "reasoning_adapter.py reads provider from config and instantiates the correct client",
                        "Bedrock path uses boto3.client('bedrock-runtime') with Converse API",
                        "Dev fallback (no API key) still works and is tested",
                        "Env vars: QBR_REASONING_PROVIDER, QBR_REASONING_MODEL_ID, AWS_REGION",
                        "Unit test: test_reasoning_provider_switch.py",
                    ],
                    "branch": "story/QBR-201-multi-model-routing",
                    "files": "qbr_agent/reasoning_adapter.py, config/ai_config.yaml",
                },
                {
                    "id": "QBR-202", "title": "Step 3 prompt improvements for insight quality",
                    "type": "Story", "points": 3, "hours": "8h", "phase": "2",
                    "story": "As a business analyst, I want AI-generated insights to include specific % changes, business context, and recommended action items.",
                    "ac": [
                        "Prompt template requires: observation, magnitude (% delta), business interpretation, recommended action",
                        "Insights include confidence score (high/medium/low)",
                        "Output schema validated: metric, observation, delta, context, action, confidence",
                        "A/B test prompt stored separately in config/prompts/step3_v2.yaml",
                        "Unit test: test_insight_schema_validation.py",
                    ],
                    "branch": "story/QBR-202-step3-prompt-improvements",
                    "files": "qbr_agent/reasoning_adapter.py, config/prompts/step3_v2.yaml",
                },
                {
                    "id": "QBR-203", "title": "Step 2 DQ AI interpretation messages",
                    "type": "Story", "points": 2, "hours": "5h", "phase": "2",
                    "story": "As an account manager, I want data quality issues explained in plain English so I can understand whether an anomaly is a data problem or a real signal.",
                    "ac": [
                        "Each DQ anomaly generates an AI-written plain-language message",
                        "Messages are stored in ExtractedDocument.dq_flags array",
                        "DQ summary shown in chat response after upload",
                        "Max 3 DQ messages per upload",
                        "Unit test: test_dq_ai_messages.py",
                    ],
                    "branch": "story/QBR-203-dq-ai-messages",
                    "files": "qbr_agent/pipeline.py, parsers/ingestion_pipeline.py",
                },
                {
                    "id": "QBR-204", "title": "Historical trend callouts with AI interpretation",
                    "type": "Story", "points": 4, "hours": "10h", "phase": "2",
                    "story": "As a client, I want the QBR deck to include AI-written callout text that explains what changed quarter-over-quarter.",
                    "ac": [
                        "Step 4 AI callouts generated for: QoQ spikes (>15%), drops (>10%), consecutive trends (3+ quarters)",
                        "Callouts distinguish between definition changes and genuine performance shifts",
                        "Each callout maps to a specific slide and metric",
                        "Callouts stored in insights_log under trend_callouts key",
                        "Unit test: test_trend_callout_generation.py",
                    ],
                    "branch": "story/QBR-204-trend-callouts",
                    "files": "qbr_agent/pipeline.py",
                },
                {
                    "id": "QBR-205", "title": "Narrative tone configuration (executive vs. analyst mode)",
                    "type": "Story", "points": 3, "hours": "6h", "phase": "2",
                    "story": "As an account manager, I want to choose between 'Executive' and 'Analyst' narrative tone so the deck matches the audience.",
                    "ac": [
                        "POST /ask and run_qbr_report tool accept narrative_tone: executive | analyst parameter",
                        "Step 5 prompt branches on tone: executive = 1-sentence per insight, analyst = 3-sentence with data references",
                        "Tone config stored in qbr_outline.yaml as default_tone",
                        "Integration test: test_narrative_tone_switching.py",
                    ],
                    "branch": "story/QBR-205-narrative-tone-config",
                    "files": "qbr_agent/pipeline.py, config/qbr_outline.yaml, agent/tools.py",
                },
            ],
        },
        {
            "id": "QBR-E3",
            "title": "Agent Memory & Context",
            "emoji": "🧩",
            "color": "pink_background",
            "goal": "Give the LangGraph agent persistent memory of past QBRs, company goals, and conversation history.",
            "phase": "2", "priority": "High", "labels": "agent, memory",
            "stories": [
                {
                    "id": "QBR-301", "title": "In-session conversation memory (LangGraph checkpointer)",
                    "type": "Story", "points": 5, "hours": "8h", "phase": "2",
                    "story": "As a user chatting with the agent, I want it to remember what I said earlier so I don't have to repeat myself.",
                    "ac": [
                        "LangGraph MemorySaver checkpointer added to agent/graph.py",
                        "POST /ask accepts optional session_id; same session_id reuses same thread",
                        "Agent can answer 'what was the revenue I mentioned?' referencing earlier message",
                        "Session history stored in data_store/sessions/{session_id}.json",
                        "Sessions expire after 24h (cleanup job or TTL)",
                        "Integration test: test_agent_session_memory.py",
                    ],
                    "branch": "story/QBR-301-agent-session-memory",
                    "files": "agent/graph.py, agent/run.py, app/api/query_routes.py",
                },
                {
                    "id": "QBR-302", "title": "Past QBR summaries as persistent agent context",
                    "type": "Story", "points": 4, "hours": "8h", "phase": "2",
                    "story": "As a user, I want the agent to automatically reference last quarter's QBR insights when I ask questions about a brand.",
                    "ac": [
                        "After each report generation, a structured summary is stored in data_store/qbr_summaries/{brand_id}.json",
                        "Agent get_metrics tool loads and prepends the summary to its context for the brand",
                        "Summary is indexed in ChromaDB so search_docs can retrieve it",
                        "Max 4 prior quarters stored per brand (configurable)",
                        "Unit test: test_qbr_summary_storage.py",
                    ],
                    "branch": "story/QBR-302-past-qbr-summaries",
                    "files": "agent/tools.py, store/structured.py, qbr_agent/pipeline.py",
                },
                {
                    "id": "QBR-303", "title": "Company goals storage and retrieval tool",
                    "type": "Story", "points": 4, "hours": "6h", "phase": "2",
                    "story": "As an account manager, I want to store a brand's annual goals so the agent can reference them when generating insights.",
                    "ac": [
                        "POST /brands/{brand_id}/goals stores free-text goals",
                        "Goals are indexed in ChromaDB for semantic retrieval",
                        "New LangGraph tool get_brand_goals(brand_id) added to agent",
                        "Step 3 reasoning prompt includes goals in context when available",
                        "Integration test: test_brand_goals_workflow.py",
                    ],
                    "branch": "story/QBR-303-company-goals-storage",
                    "files": "app/api/brand_routes.py, agent/tools.py, store/brand_goals.py",
                },
                {
                    "id": "QBR-304", "title": "Multi-turn follow-up question support",
                    "type": "Story", "points": 3, "hours": "4h", "phase": "2",
                    "story": "As a user, I want to ask follow-up questions like 'Why?' or 'Drill down on that metric' and have the agent understand the context.",
                    "ac": [
                        "Agent passes full message history to LLM on each turn",
                        "Chat UI sends session_id cookie/header on every message",
                        "Follow-up questions tested: 'Tell me more', 'What caused that?', 'Show me the trend' all work",
                        "Integration test: test_multi_turn_followup.py",
                    ],
                    "branch": "story/QBR-304-multi-turn-followup",
                    "files": "agent/run.py, app/static/index.html",
                },
            ],
        },
        {
            "id": "QBR-E4",
            "title": "Report Output & Delivery",
            "emoji": "📤",
            "color": "red_background",
            "goal": "Expand report output formats and deliver a complete review-to-send workflow with notifications.",
            "phase": "2", "priority": "Medium", "labels": "reports, workflow",
            "stories": [
                {
                    "id": "QBR-401", "title": "PDF export endpoint",
                    "type": "Story", "points": 5, "hours": "12h", "phase": "2",
                    "story": "As an account manager, I want to download the QBR as a PDF so I can share it via email without requiring PowerPoint.",
                    "ac": [
                        "GET /download/pdf/{brand_id}/{quarter} converts the latest .pptx to PDF",
                        "Primary: LibreOffice headless for high-fidelity conversion",
                        "Fallback: generate a PDF from insights data using reportlab",
                        "Response sets Content-Type: application/pdf",
                        "Dockerfile updated to include LibreOffice headless",
                        "Integration test: test_pdf_export.py",
                    ],
                    "branch": "story/QBR-401-pdf-export",
                    "files": "app/api/report_routes.py, services/pdf_export.py, Dockerfile",
                },
                {
                    "id": "QBR-402", "title": "Report review UI panel in chat",
                    "type": "Story", "points": 5, "hours": "12h", "phase": "2",
                    "story": "As an account manager, I want the chat UI to show a review panel after a report is generated — with Approve, Deny, and Send buttons.",
                    "ac": [
                        "After run_qbr_report returns, chat UI renders a card with Approve / Deny / Send buttons",
                        "Buttons call POST /reports/{id}/approve, /deny, /send respectively",
                        "Status badge updates in real-time after action",
                        "Review panel is dismissible",
                        "Integration test: test_report_review_ui_flow.py",
                    ],
                    "branch": "story/QBR-402-report-review-ui",
                    "files": "app/static/index.html",
                },
                {
                    "id": "QBR-403", "title": "Email notification for report review requests",
                    "type": "Story", "points": 3, "hours": "6h", "phase": "2",
                    "story": "As an account manager, I want to receive an email when a QBR report is ready for review.",
                    "ac": [
                        "When run_qbr_report completes, send email to REVIEW_EMAIL env var",
                        "Email includes: brand name, quarter, download link, Approve / Deny action buttons",
                        "Uses SMTP (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD)",
                        "Gracefully skips email if REVIEW_EMAIL not set",
                        "Unit test: test_email_notification.py (mock SMTP)",
                    ],
                    "branch": "story/QBR-403-email-notification",
                    "files": "services/email_service.py, qbr_agent/pipeline.py",
                },
                {
                    "id": "QBR-404", "title": "Report versioning & history endpoint",
                    "type": "Story", "points": 3, "hours": "4h", "phase": "2",
                    "story": "As an account manager, I want to see all previously generated versions of a brand's QBR deck.",
                    "ac": [
                        "GET /reports/history/{brand_id} returns list of all generated reports sorted by timestamp",
                        "Each entry includes: report_id, quarter, generated_at, status, deck_filename, download_url",
                        "GET /reports/history/{brand_id}/{quarter} filters by quarter",
                        "Integration test: test_report_history.py",
                    ],
                    "branch": "story/QBR-404-report-versioning",
                    "files": "app/api/report_routes.py, store/report_state.py",
                },
                {
                    "id": "QBR-405", "title": "Bulk report approval and send actions",
                    "type": "Story", "points": 3, "hours": "5h", "phase": "3",
                    "story": "As a team lead managing 20+ brands, I want to approve and send multiple QBR reports in one action.",
                    "ac": [
                        "POST /reports/bulk-approve accepts { report_ids: [...] } and approves all",
                        "POST /reports/bulk-send approves and sends all in one call",
                        "Partial success: returns per-report status array",
                        "Rate-limited to 50 reports per request",
                        "Integration test: test_bulk_report_actions.py",
                    ],
                    "branch": "story/QBR-405-bulk-report-actions",
                    "files": "app/api/report_routes.py",
                },
            ],
        },
        {
            "id": "QBR-E5",
            "title": "Infrastructure & Scale",
            "emoji": "⚙️",
            "color": "orange_background",
            "goal": "Replace file-based storage with PostgreSQL, move artifacts to S3, add async background workers, and implement production auth.",
            "phase": "3", "priority": "High (for production)", "labels": "infra, scale",
            "stories": [
                {
                    "id": "QBR-501", "title": "PostgreSQL migration for structured store",
                    "type": "Story", "points": 8, "hours": "24h", "phase": "3",
                    "story": "As a developer, I want all extracted documents, metrics, and report records stored in PostgreSQL.",
                    "ac": [
                        "store/db.py using SQLAlchemy async with asyncpg driver",
                        "Tables: documents, extracted_metrics, reports, send_log, qbr_summaries",
                        "Migration scripts using Alembic: alembic upgrade head",
                        "store/structured.py refactored to use DB backend (JSON fallback kept)",
                        "Env var: DATABASE_URL=postgresql+asyncpg://user:pass@host/dbname",
                        "Integration test: test_postgres_store.py (using testcontainers)",
                    ],
                    "branch": "story/QBR-501-postgres-store",
                    "files": "store/db.py, store/migrations/, store/structured.py",
                },
                {
                    "id": "QBR-502", "title": "S3 artifact storage for generated decks and insights logs",
                    "type": "Story", "points": 5, "hours": "8h", "phase": "3",
                    "story": "As a developer, I want generated PPTX decks and insights logs uploaded to S3 automatically.",
                    "ac": [
                        "After Step 6, deck uploaded to s3://{QBR_BUCKET}/decks/{brand}/{quarter}/",
                        "After Step 7, insights log uploaded to s3://{QBR_BUCKET}/logs/",
                        "Download endpoints generate pre-signed S3 URLs (expiry: 1h) when QBR_BUCKET is set",
                        "Local file fallback when QBR_BUCKET not set",
                        "Integration test: test_s3_artifact_storage.py (mock via moto)",
                    ],
                    "branch": "story/QBR-502-s3-artifact-storage",
                    "files": "store/s3_client.py, qbr_agent/pipeline.py, app/api/report_routes.py",
                },
                {
                    "id": "QBR-503", "title": "Background job queue for pipeline (Celery + Redis)",
                    "type": "Story", "points": 8, "hours": "20h", "phase": "3",
                    "story": "As a user, I want QBR generation to run in the background and notify me when it's done.",
                    "ac": [
                        "POST /ask with QBR generation intent returns immediately with job_id",
                        "Celery worker processes pipeline asynchronously",
                        "GET /jobs/{job_id} returns job status: queued | running | completed | failed",
                        "Chat UI receives SSE event on completion and displays download link",
                        "docker-compose.yml includes Redis + Celery worker services",
                        "Integration test: test_background_pipeline.py",
                    ],
                    "branch": "story/QBR-503-background-job-queue",
                    "files": "workers/pipeline_worker.py, workers/celery_app.py, docker-compose.yml",
                },
                {
                    "id": "QBR-504", "title": "JWT authentication & user management",
                    "type": "Story", "points": 6, "hours": "14h", "phase": "3",
                    "story": "As a team admin, I want account managers to log in with a username and password, and have their sessions expire.",
                    "ac": [
                        "POST /auth/login issues a JWT (HS256, 8h expiry)",
                        "Protected endpoints require Authorization: Bearer <token>",
                        "POST /auth/register for initial user setup (admin-only)",
                        "Users stored in PostgreSQL users table with bcrypt-hashed passwords",
                        "QBR_API_KEY simple auth still supported for integrations",
                        "Integration test: test_jwt_auth.py",
                    ],
                    "branch": "story/QBR-504-jwt-auth",
                    "files": "app/api/auth_routes.py, store/user_store.py, app/dependencies.py",
                },
                {
                    "id": "QBR-505", "title": "CI/CD pipeline: GitHub Actions → Docker → Fly.io",
                    "type": "Story", "points": 5, "hours": "8h", "phase": "3",
                    "story": "As a developer, I want every push to main to automatically run tests and deploy to Fly.io.",
                    "ac": [
                        ".github/workflows/ci.yml: lint (ruff) → test (pytest) → build Docker image",
                        ".github/workflows/deploy.yml: on merge to main → deploy to Fly.io via flyctl",
                        "Tests run in under 3 minutes on GitHub Actions",
                        "Failed tests block the deploy",
                        "Secrets: FLY_API_TOKEN, OPENAI_API_KEY stored as GitHub Actions secrets",
                    ],
                    "branch": "story/QBR-505-ci-cd-pipeline",
                    "files": ".github/workflows/ci.yml, .github/workflows/deploy.yml",
                },
            ],
        },
        {
            "id": "QBR-E6",
            "title": "Dashboard & UX",
            "emoji": "🎨",
            "color": "green_background",
            "goal": "Improve the chat UI and Streamlit dashboard with real-time pipeline progress, insight cards, and portfolio views.",
            "phase": "2–3", "priority": "Medium", "labels": "frontend, ux",
            "stories": [
                {
                    "id": "QBR-601", "title": "Chat UI insight cards after report generation",
                    "type": "Story", "points": 4, "hours": "6h", "phase": "2",
                    "story": "As a user, I want to see a visual summary of the top insights immediately after a QBR report is generated.",
                    "ac": [
                        "After report generation, chat UI fetches GET /insights/{brand_id}/{quarter} and renders insight cards",
                        "Each card shows: metric name, trend arrow (↑/↓), delta %, observation, action",
                        "Summary row shows total metrics analyzed and quarter period",
                        "Download deck button prominently below cards",
                    ],
                    "branch": "story/QBR-601-insight-cards",
                    "files": "app/static/index.html",
                },
                {
                    "id": "QBR-602", "title": "Real-time pipeline progress via SSE",
                    "type": "Story", "points": 6, "hours": "14h", "phase": "3",
                    "story": "As a user, I want to see a step-by-step progress bar as the QBR pipeline runs.",
                    "ac": [
                        "GET /reports/{job_id}/progress serves Server-Sent Events stream",
                        "Pipeline emits events: step_start, step_complete, pipeline_done, pipeline_error",
                        "Chat UI shows animated progress bar updating in real-time",
                        "On pipeline_done, download link appears. On pipeline_error, retry button shown",
                    ],
                    "branch": "story/QBR-602-pipeline-progress-sse",
                    "files": "app/api/job_routes.py, workers/pipeline_worker.py, app/static/index.html",
                },
                {
                    "id": "QBR-603", "title": "Multi-brand portfolio overview dashboard",
                    "type": "Story", "points": 5, "hours": "10h", "phase": "3",
                    "story": "As a team lead, I want a dashboard page that shows all brands, their latest QBR status, and key metrics at a glance.",
                    "ac": [
                        "GET /dashboard serves a portfolio overview page",
                        "Each brand card shows: brand name, latest quarter, status badge, top metric delta",
                        "Sortable by: status, quarter, brand name. Filterable by: status",
                        "Updates without page refresh (polling every 30s or SSE)",
                    ],
                    "branch": "story/QBR-603-portfolio-dashboard",
                    "files": "dashboard/overview.py or app/static/dashboard.html",
                },
                {
                    "id": "QBR-604", "title": "Trend chart rendering in chat UI",
                    "type": "Story", "points": 5, "hours": "10h", "phase": "3",
                    "story": "As a user, I want to see inline trend charts in the chat after asking 'Show me the GMV trend'.",
                    "ac": [
                        "Agent chart_summary tool generates a Chart.js-compatible data structure",
                        "New endpoint POST /charts/inline returns rendered SVG or base64 PNG",
                        "Chat UI renders the chart inline in the message bubble",
                        "Supports: line chart (trend), bar chart (comparison), sparkline (summary)",
                    ],
                    "branch": "story/QBR-604-inline-trend-charts",
                    "files": "agent/tools.py, app/api/chart_routes.py, app/static/index.html",
                },
                {
                    "id": "QBR-605", "title": "Mobile-responsive chat UI + dark mode",
                    "type": "Story", "points": 4, "hours": "6h", "phase": "3",
                    "story": "As an account manager reviewing QBRs on my phone, I want the chat UI to be usable on mobile with a dark mode option.",
                    "ac": [
                        "Chat UI uses CSS grid/flexbox responsive layout (no horizontal scroll on 375px width)",
                        "Message bubbles, upload button, insight cards all reflow correctly on mobile",
                        "Dark mode toggle stored in localStorage",
                        "Dark/light CSS variables defined; no hardcoded colors",
                    ],
                    "branch": "story/QBR-605-responsive-dark-mode",
                    "files": "app/static/index.html",
                },
            ],
        },
        {
            "id": "QBR-E7",
            "title": "Integrations & Connectors",
            "emoji": "🔗",
            "color": "gray_background",
            "goal": "Extend QBR Creator to integrate with tools account managers already use — Slack, email, Zapier, and data warehouses.",
            "phase": "4", "priority": "Medium", "labels": "integrations",
            "stories": [
                {
                    "id": "QBR-701", "title": "Zapier / n8n webhook trigger for new reports",
                    "type": "Story", "points": 3, "hours": "6h", "phase": "4",
                    "story": "As an operations manager, I want a webhook fired when a QBR report is ready so I can trigger downstream automations.",
                    "ac": [
                        "WEBHOOK_URL env var; when set, POST to it on pipeline completion",
                        "Payload: { brand_id, quarter, status, download_url }",
                        "Webhook retry logic: 3 attempts with exponential backoff",
                        "Webhook secret signing: X-QBR-Signature header (HMAC-SHA256)",
                        "GET /webhooks/test endpoint to validate connectivity",
                    ],
                    "branch": "story/QBR-701-webhook-trigger",
                    "files": "services/webhook_service.py, qbr_agent/pipeline.py",
                },
                {
                    "id": "QBR-702", "title": "Slack notification integration",
                    "type": "Story", "points": 4, "hours": "8h", "phase": "4",
                    "story": "As an account manager, I want a Slack message when my QBR is ready for review, with Approve and Download buttons.",
                    "ac": [
                        "SLACK_BOT_TOKEN + SLACK_CHANNEL_ID env vars",
                        "On report completion, send Block Kit message with: brand, quarter, top insight, Approve + Download buttons",
                        "On approve/deny, update the Slack message with the new status",
                        "Gracefully skips when Slack vars not set",
                    ],
                    "branch": "story/QBR-702-slack-notification",
                    "files": "services/slack_service.py",
                },
                {
                    "id": "QBR-703", "title": "GPT Store action schema improvements",
                    "type": "Story", "points": 2, "hours": "3h", "phase": "4",
                    "story": "As a GPT Store user, I want clearer, friendlier error messages when uploads or report generation fail.",
                    "ac": [
                        "All API error responses include a user_message field",
                        "OpenAPI descriptions updated for all endpoints",
                        "POST /upload/text returns column preview on success",
                        "401/403 errors return re-authentication instructions",
                    ],
                    "branch": "story/QBR-703-gpt-store-improvements",
                    "files": "app/api/upload_routes.py, app/api/report_routes.py",
                },
                {
                    "id": "QBR-704", "title": "Snowflake / BigQuery data source connector",
                    "type": "Story", "points": 8, "hours": "28h", "phase": "4",
                    "story": "As a data engineer, I want to connect QBR Creator directly to Snowflake so report data is always pulled fresh.",
                    "ac": [
                        "POST /connectors/snowflake/query accepts SQL, executes via snowflake-connector-python",
                        "POST /connectors/bigquery/query same for BigQuery",
                        "Connector config stored per brand in data_store/connectors/{brand_id}.json",
                        "Credentials stored encrypted (AES-256-GCM) at rest",
                    ],
                    "branch": "story/QBR-704-warehouse-connectors",
                    "files": "services/warehouse_connector.py, app/api/connector_routes.py",
                },
                {
                    "id": "QBR-705", "title": "Notion page sync for insights log",
                    "type": "Story", "points": 5, "hours": "10h", "phase": "4",
                    "story": "As an account manager using Notion, I want the QBR insights log automatically synced to a Notion page after generation.",
                    "ac": [
                        "NOTION_API_KEY + NOTION_DB_ID env vars",
                        "On report completion, creates/updates a Notion page with: brand, quarter, insights table, download link, status",
                        "Sync is idempotent (update existing page if already exists for that brand+quarter)",
                        "Gracefully skips when Notion vars not set",
                    ],
                    "branch": "story/QBR-705-notion-sync",
                    "files": "services/notion_service.py",
                },
            ],
        },
    ]

    for epic_idx, epic in enumerate(epics):
        color = EPIC_COLORS[epic_idx % len(EPIC_COLORS)]
        bg_color = epic.get("color", f"{color}_background")

        # Epic header
        blocks.append(heading1(f"{epic['emoji']} {epic['id']} — {epic['title']}"))
        blocks.append(callout(
            f"Goal: {epic['goal']}  |  Phase: {epic['phase']}  |  Priority: {epic['priority']}  |  Labels: {epic['labels']}",
            emoji=epic["emoji"],
            color=bg_color,
        ))

        # Stories as toggle blocks
        for story in epic["stories"]:
            ac_todos = [todo(ac, checked=False) for ac in story["ac"]]
            story_children = [
                callout(
                    f"👤 {story['story']}",
                    emoji="👤",
                    color="yellow_background",
                ),
                paragraph(
                    f"**Type:** {story['type']}  |  **Story Points:** {story['points']}  |  "
                    f"**Estimated Hours:** {story['hours']}  |  **Phase:** {story['phase']}"
                ),
                heading3("✅ Acceptance Criteria"),
                *ac_todos,
                heading3("🔧 Technical Notes"),
                bulleted(f"**Branch:** `{story['branch']}`"),
                bulleted(f"**Files:** `{story['files']}`"),
            ]
            blocks.append(toggle(
                f"{story['id']} · {story['title']}  [{story['hours']}]",
                children=story_children,
                color=f"{color}_background" if color != "default" else "default",
            ))

        blocks.append(divider())

    # ── Sprint Planning Summary ──────────────────────────────────────────────
    blocks.append(heading1("📅 Sprint Planning Summary"))

    blocks.append(heading2("Sprint 1 (2 weeks) — Agent Memory + Ingestion Hardening"))
    blocks.append(table(
        ["Ticket", "Est. Hours", "Priority"],
        [
            ["QBR-101 · Multi-sheet Excel", "5h", "High"],
            ["QBR-103 · Schema v2 unified", "10h", "High"],
            ["QBR-104 · Ingestion error handling", "5h", "High"],
            ["QBR-301 · Agent session memory", "8h", "High"],
            ["QBR-601 · Insight cards in chat UI", "6h", "Medium"],
            ["Sprint Total", "34h", ""],
        ],
    ))

    blocks.append(heading2("Sprint 2 (2 weeks) — AI Quality + Report Delivery"))
    blocks.append(table(
        ["Ticket", "Est. Hours", "Priority"],
        [
            ["QBR-201 · Multi-model routing", "10h", "High"],
            ["QBR-202 · Step 3 prompt improvements", "8h", "High"],
            ["QBR-302 · Past QBR summaries", "8h", "High"],
            ["QBR-401 · PDF export", "12h", "Medium"],
            ["QBR-402 · Review UI panel", "12h", "Medium"],
            ["Sprint Total", "50h", ""],
        ],
    ))

    blocks.append(heading2("Sprint 3 (2 weeks) — Memory + Workflow Completion"))
    blocks.append(table(
        ["Ticket", "Est. Hours", "Priority"],
        [
            ["QBR-303 · Company goals storage", "6h", "Medium"],
            ["QBR-304 · Multi-turn follow-up", "4h", "Medium"],
            ["QBR-403 · Email notification", "6h", "Medium"],
            ["QBR-404 · Report versioning", "4h", "Low"],
            ["QBR-203 · DQ AI messages", "5h", "Low"],
            ["Sprint Total", "25h", ""],
        ],
    ))

    blocks.append(heading2("Sprint 4–6 — Infrastructure Scale (Phase 3)"))
    blocks.append(table(
        ["Ticket", "Est. Hours", "Priority"],
        [
            ["QBR-501 · PostgreSQL migration", "24h", "High"],
            ["QBR-503 · Background job queue", "20h", "High"],
            ["QBR-502 · S3 artifact storage", "8h", "High"],
            ["QBR-504 · JWT auth", "14h", "Medium"],
            ["QBR-505 · CI/CD pipeline", "8h", "Medium"],
            ["QBR-602 · Pipeline progress SSE", "14h", "Medium"],
            ["QBR-603 · Portfolio dashboard", "10h", "Medium"],
            ["Sprint Total", "98h", ""],
        ],
    ))

    blocks.append(heading2("Sprint 7–9 — Integrations (Phase 4)"))
    blocks.append(table(
        ["Ticket", "Est. Hours", "Priority"],
        [
            ["QBR-701 · Zapier webhook", "6h", "Medium"],
            ["QBR-702 · Slack notification", "8h", "Medium"],
            ["QBR-604 · Inline trend charts", "10h", "Medium"],
            ["QBR-704 · Warehouse connectors", "28h", "Low"],
            ["QBR-705 · Notion sync", "10h", "Low"],
            ["Sprint Total", "62h", ""],
        ],
    ))

    blocks.append(divider())
    blocks.append(heading2("Total Estimate (Revised — Realistic)"))
    blocks.append(table(
        ["Phase", "Tickets", "Hours", "Notes"],
        [
            ["Phase 1 (complete)", "22 tickets", "255h", "Built from scratch — MVP + full AI pipeline"],
            ["Phase 2 (Sprint 1–3)", "15 tickets", "~109h", "Memory, PDF, review UI, ingestion hardening"],
            ["Phase 3 (Sprint 4–6)", "7 tickets", "~98h", "PostgreSQL, S3, workers, auth, CI/CD"],
            ["Phase 4 (Sprint 7–9)", "13 tickets", "~127h", "Integrations, dashboard, warehouse connectors"],
            ["Total remaining", "35 tickets", "~334h", "~21 working weeks at 4h/day focused"],
            ["Project Grand Total", "57 tickets", "~589h", "Phases 1–4 end-to-end"],
        ],
    ))

    blocks.append(divider())
    blocks.append(quote(
        "This page is the single source of truth for QBR Creator engineering work. "
        "Each story branch is named story/QBR-{number}-{slug} and maps 1:1 to a ticket above."
    ))

    return blocks


# ---------------------------------------------------------------------------
# Notion API helpers
# ---------------------------------------------------------------------------

class NotionClient:
    def __init__(self, token: str):
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json",
        }

    def _post(self, path: str, body: dict, timeout: int = 90) -> dict:
        for attempt in range(1, 4):
            try:
                r = requests.post(f"{API_BASE}{path}", headers=self.headers,
                                  json=body, timeout=timeout)
                if r.status_code == 429:
                    wait = int(r.headers.get("Retry-After", 10))
                    print(f"  ⏳ Rate limited — waiting {wait}s…")
                    time.sleep(wait)
                    continue
                if not r.ok:
                    print(f"  ✗ Notion API error {r.status_code}: {r.text[:400]}")
                    r.raise_for_status()
                return r.json()
            except requests.exceptions.ReadTimeout:
                wait = attempt * 10
                print(f"  ⚠ Timeout on attempt {attempt}/3 — retrying in {wait}s…")
                time.sleep(wait)
        raise RuntimeError("POST to Notion API failed after 3 attempts")

    def _patch(self, path: str, body: dict, timeout: int = 90) -> dict:
        for attempt in range(1, 4):
            try:
                r = requests.patch(f"{API_BASE}{path}", headers=self.headers,
                                   json=body, timeout=timeout)
                if r.status_code == 429:
                    wait = int(r.headers.get("Retry-After", 10))
                    print(f"  ⏳ Rate limited — waiting {wait}s…")
                    time.sleep(wait)
                    continue
                if not r.ok:
                    print(f"  ✗ Notion API error {r.status_code}: {r.text[:400]}")
                    r.raise_for_status()
                return r.json()
            except requests.exceptions.ReadTimeout:
                wait = attempt * 10
                print(f"  ⚠ Timeout on attempt {attempt}/3 — retrying in {wait}s…")
                time.sleep(wait)
        raise RuntimeError("PATCH to Notion API failed after 3 attempts")

    def create_page(self, parent_id: str, title: str) -> str:
        """Create a blank page; return its page_id."""
        body = {
            "parent": {"type": "page_id", "page_id": parent_id},
            "properties": {
                "title": {"title": [{"text": {"content": title}}]}
            },
            "icon": {"type": "emoji", "emoji": "📊"},
            "cover": {"type": "external", "external": {"url": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1200"}},
        }
        result = self._post("/pages", body)
        return result["id"]

    def append_blocks(self, page_id: str, blocks: list[dict]) -> None:
        """Append blocks in small chunks with progress reporting.

        Notion recommends ≤20 blocks per request for complex nested content.
        We use 15 to be conservative given toggles with many children.
        """
        chunk_size = 15
        total_chunks = (len(blocks) + chunk_size - 1) // chunk_size
        for idx, i in enumerate(range(0, len(blocks), chunk_size), start=1):
            chunk = blocks[i:i + chunk_size]
            print(f"  Chunk {idx}/{total_chunks} ({len(chunk)} blocks)…", end=" ", flush=True)
            self._patch(f"/blocks/{page_id}/children", {"children": chunk})
            print("✓")
            # Respect Notion's 3 req/s rate limit
            time.sleep(0.5)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Push QBR roadmap to Notion")
    parser.add_argument("--token", default=os.environ.get("NOTION_API_KEY", ""),
                        help="Notion integration token (or set NOTION_API_KEY)")
    parser.add_argument("--parent", required=True,
                        help="Parent page ID (32-char hex, no dashes needed)")
    args = parser.parse_args()

    token = args.token.strip()
    if not token:
        print("Error: provide --token or set NOTION_API_KEY env var")
        sys.exit(1)

    parent_id = args.parent.replace("-", "").strip()
    if len(parent_id) != 32:
        print(f"Warning: parent ID looks unusual (length {len(parent_id)}). Proceeding anyway.")

    client = NotionClient(token)

    print("Creating Notion page…")
    page_id = client.create_page(parent_id, "QBR Creator — Product Requirements, Epics & Jira Stories")
    print(f"  ✓ Page created: https://notion.so/{page_id.replace('-', '')}")

    print("Building blocks…")
    blocks = build_page_blocks()
    print(f"  ✓ {len(blocks)} top-level blocks ready")

    total_chunks = (len(blocks) + 14) // 15
    print(f"Uploading {len(blocks)} blocks in {total_chunks} chunks (may take ~{total_chunks}–{total_chunks*2}s)…")
    client.append_blocks(page_id, blocks)

    print(f"\n✅ Done!  Open your page:\n   https://notion.so/{page_id.replace('-', '')}")


if __name__ == "__main__":
    main()
