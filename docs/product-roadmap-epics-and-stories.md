# QBR Creator — Product Requirements, Epics & Jira Stories
> **Living Document** · Last updated: 2026-03-17 · Owner: Sheikh Ali
> Notion source: https://www.notion.so/QBR-Creator-Product-Requirements-Phased-Roadmap-31f4523551a5800784b2e2e53afc7e34

---

## Product Vision

**QBR Creator** is an AI-powered Business Analyst Agent that transforms quarterly brand data into fully formatted, client-ready Quarterly Business Review PowerPoint decks. It combines a deterministic 7-step pipeline (ingest → quality → insights → trends → narrative → deck → log) with a conversational LangGraph agent, enabling account managers to ask natural-language questions, generate reports, and deliver them to clients — all from a single chat interface.

---

## Phase 1 Retrospective — What Was Actually Built

> Phase 1 is complete. This section breaks down what was built and how long it realistically took.
> Total Phase 1 investment: **~255 hours** across 22 tickets in 3 sub-epics.
> _(See the full ticket-by-ticket breakdown below the Current State table)_

---

## Current State (Sprint 0 baseline — March 2026)

| Component | Status |
|-----------|--------|
| FastAPI app + chat UI | ✅ Live |
| 7-step QBR pipeline (ingest → deck → log) | ✅ Live |
| LangGraph agent with 7 tools | ✅ Live |
| Multi-format parsers (CSV, Excel, PPT, PDF, TXT) | ✅ Live |
| ChromaDB vector store | ✅ Live |
| File-based structured store | ✅ Live |
| Report review workflow (approve/deny/send) | ✅ Live |
| Claude MCP (stdio + SSE) | ✅ Live |
| GPT Store Custom Actions | ✅ Live |
| Dockerfile + deployment docs | ✅ Live |
| PostgreSQL structured store | ❌ Not started |
| S3 artifact storage | ❌ Not started |
| Background workers (Celery/Redis) | ❌ Not started |
| JWT auth + user management | ❌ Not started |
| Agent memory (conversation + past QBRs) | ❌ Not started |
| PDF export | ❌ Not started |
| Real-time pipeline progress (SSE) | ❌ Not started |
| Email/Slack notifications | ❌ Not started |
| CI/CD pipeline | ❌ Not started |

---

## Release Phases

| Phase | Label | Goal | Target |
|-------|-------|------|--------|
| Phase 1 | `mvp` | Core pipeline + agent + chat UI | ✅ Done |
| Phase 2 | `agent-v2` | Memory, PDF export, review UI | Sprint 1–3 |
| Phase 3 | `scale` | PostgreSQL, S3, workers, auth | Sprint 4–6 |
| Phase 4 | `product` | Integrations, dashboard, CI/CD | Sprint 7–9 |

---

---

# PHASE 1 RETROSPECTIVE — Tickets & Realistic Hour Breakdown

> These are **retrospective estimates** — what Phase 1 actually cost to build,
> broken down by component based on the real codebase (6,529 lines, 57 files).
> Same methodology as Phase 2+: coding + testing + debugging + PR-ready polish.

---

## EPIC QBR-E0A — Core 7-Step Pipeline
> `qbr_agent/` · 12 files · 1,708 lines · Pure Python, no external API dependencies

### P1-01 · Data models & config foundation
**Type:** Completed | **Est. Hours:** 10h | **Files:** `qbr_agent/models.py` (201 lines), `config/*.yaml` (4 files, 164 lines)

What was built:
- Full Pydantic domain model: `KPIRecord`, `Brand`, `Insight`, `InsightType`, `TrendView`, `DeckModel`, `SectionModel`, `SlideModel`, `VisualElement`, `GenerationConfig`, `DataQualityIssue`
- 4 YAML config files: `ai_config.yaml`, `field_mapping.yaml`, `qbr_outline.yaml`, `baseline_kpis.yaml`

Why it took 10h: Designing the data contracts that the entire system depends on requires iteration — wrong models early means refactors everywhere. Multiple rounds of `GenerationConfig`, `DeckModel` schema changes before settling.

---

### P1-02 · Step 1: Data ingestion & field mapping
**Type:** Completed | **Est. Hours:** 10h | **Files:** `qbr_agent/ingest.py` (141 lines), `config/field_mapping.yaml`

What was built:
- Config-driven field normalization: raw CSV/Excel column names → internal `KPIRecord` schema
- Deduplication, type casting, period detection (month/quarter/year)
- Handles alias columns: `gmv`, `Gross Merchandise Value`, `revenue` → same internal key

Why it took 10h: Field mapping is deceptively simple to write, hard to get right. Real-world data exports have inconsistent column names, mixed types, and unexpected nulls.

---

### P1-03 · Step 2: Data quality checks
**Type:** Completed | **Est. Hours:** 6h | **Files:** Part of `qbr_agent/pipeline.py`, `qbr_agent/models.py` (`DataQualityIssue`)

What was built:
- Statistical anomaly detection: missing values, zero-value sequences, threshold breaches, sudden QoQ drops >40%
- `DataQualityIssue` model with field, issue type, severity, description
- DQ issues passed to Step 3 AI for interpretation

Why it took 6h: Threshold tuning + edge cases (e.g. new brand with no prior quarter has "drop" of 100% that is actually valid).

---

### P1-04 · Step 3: AI reasoning adapter (multi-provider + dev fallback)
**Type:** Completed | **Est. Hours:** 24h | **Files:** `qbr_agent/reasoning_adapter.py` (282 lines)

What was built:
- LLM-powered metric selection + insight generation
- Provider support: OpenAI (ChatCompletion), Anthropic (Messages API), AWS Bedrock (Converse API)
- Dev fallback: template-based insight generation when no API key is set — system runs without any LLM cost
- JSON parsing with regex fallback when LLM returns non-JSON
- Config-driven: `ai_config.yaml` controls provider, model_id, max_tokens, temperature per environment

Why it took 24h: This is the hardest ticket in Phase 1.
- Prompt had to be iterated ~8 times to reliably get structured JSON back
- Bedrock Converse API has different request/response shape than OpenAI
- Dev fallback required enough signal to make the pipeline meaningful without an LLM
- JSON parsing from LLM output is always fragile — had to add regex fallback + schema validation

---

### P1-05 · Step 4: Historical comparison & trend analysis
**Type:** Completed | **Est. Hours:** 14h | **Files:** `qbr_agent/trend_views.py` (129 lines), `qbr_agent/history_service.py` (64 lines), `qbr_agent/snapshot_store.py` (200 lines)

What was built:
- KPI snapshot persistence per brand/quarter in `outputs/snapshots/`
- QoQ and MoM delta calculation across up to 4 prior quarters
- Trend view construction: series, QoQ change, callout flags (spike/drop/flat/new)
- `history_service.py`: loads prior snapshots and merges with current quarter
- `snapshot_store.py`: save/load JSON snapshots with version-aware schema

Why it took 14h: Comparative analysis requires careful handling of missing prior quarters, definition changes (a metric that appears mid-history), and correct period alignment.

---

### P1-06 · Step 5: Narrative drafting
**Type:** Completed | **Est. Hours:** 8h | **Files:** `qbr_agent/narrative_prompts.py` (81 lines), Step 5 in `pipeline.py`

What was built:
- Prompt construction from structured insights + trend data
- Executive summary generation (3–5 sentences, impact-first)
- Slide-level commentary for each section
- Tone guidance in prompt (business-appropriate, no jargon)

Why it took 8h: Narrative quality requires prompt iteration. Getting the LLM to produce business-ready prose rather than robotic lists took several rounds.

---

### P1-07 · Step 6: PPTX assembly (deck assembler)
**Type:** Completed | **Est. Hours:** 16h | **Files:** `qbr_agent/deck_assembler.py` (144 lines)

What was built:
- `python-pptx` integration with master `.potx` template
- Layout-aware slide assembly: executive summary, KPI overview, trend chart, insights table
- Chart rendering: line charts (CategoryChartData), bar charts
- Table insertion with dynamic row count
- Fallback to blank Presentation() when no master template exists

Why it took 16h: `python-pptx` is notoriously difficult. Layout slots don't always map where you expect. Charts require specific data structures. Template compatibility varies by PowerPoint version. Required extensive testing with the actual `.potx` master.

---

### P1-08 · Step 7: Insights log generation
**Type:** Completed | **Est. Hours:** 5h | **Files:** `qbr_agent/insights_log.py` (61 lines)

What was built:
- Dual output: structured JSON (with full insight metadata) + CSV (for spreadsheet use)
- Fields: metric, observation, trend direction, QoQ delta, confidence, slide placement
- Log appended (not overwritten) to allow historical audit trail

Why it took 5h: The schema design for auditability took thought. Had to match the format expected by the Streamlit dashboard and the `/insights` API endpoint.

---

### P1-09 · Pipeline orchestration & CLI
**Type:** Completed | **Est. Hours:** 10h | **Files:** `qbr_agent/pipeline.py` (317 lines), `qbr_agent/main.py` (68 lines)

What was built:
- Full 7-step pipeline with step-level error isolation (one failed step doesn't kill the run)
- `GenerationConfig` dataclass as single config object passed through all steps
- CLI via `argparse`: `--brand-id`, `--quarter`, `--input`, `--output-dir`, `--snapshot-dir`, `--history-horizon`
- Config loading from `ai_config.yaml` per environment

Why it took 10h: Wiring 7 independent steps cleanly, with proper data flow between each step and sensible error messages when one fails, required careful design of the config/state handoff.

**Epic QBR-E0A total: 103h**

---

## EPIC QBR-E0B — Agent, API & Store Layer
> `agent/`, `parsers/`, `store/`, `app/` · 30 files · ~2,700 lines

### P1-10 · Multi-format document parsers
**Type:** Completed | **Est. Hours:** 14h | **Files:** `parsers/` (8 files, 351 lines)

What was built:
- 5 parsers: CSV (pandas), Excel (openpyxl/pandas), PPT (python-pptx slide text), PDF (pdfplumber), TXT
- Common output: `ExtractedDocument` (source_type, brand_id, quarter, metrics, tables, raw_text, slides)
- `ingestion_pipeline.py`: parse → structured store → vector store → brand/quarter copy
- Auto-detection of brand_id/quarter from column values or filename pattern

Why it took 14h: Each parser has its own failure modes. PDF text extraction in particular requires handling multi-column layouts. Excel parsing needs to handle merged cells and header rows at different positions.

---

### P1-11 · Structured store (JSON index + report state)
**Type:** Completed | **Est. Hours:** 10h | **Files:** `store/structured.py` (78 lines), `store/report_state.py` (114 lines), `store/report_review.py` (158 lines)

What was built:
- `structured.py`: `documents.json` index, `get_metrics_for_brand_quarter()`, `list_documents()`, `save_extracted()`
- `report_state.py`: report lifecycle state (draft → pending_review → approved → denied → sent) + send log
- `report_review.py`: full review store with `register_report()`, `approve_report()`, `deny_report()`, `send_report_to_client()`, `get_send_log()`

Why it took 10h: Three interlocking stores with concurrent-safe file writes, backward-compatible schema evolution, and a non-trivial state machine.

---

### P1-12 · ChromaDB vector store
**Type:** Completed | **Est. Hours:** 8h | **Files:** `store/vector_store.py` (94 lines)

What was built:
- ChromaDB `PersistentClient` with `data_store/chroma/` persistence
- `add_document()`: text chunking + metadata tagging (brand_id, quarter, filename)
- `search_documents()`: cosine similarity query → top-N results with doc_id + text preview
- Uses default embeddings (no OpenAI key required) or OpenAI embeddings when key is set

Why it took 8h: ChromaDB's API changed across versions; had to handle both old and new Collection APIs. Embedding fallback logic required testing with and without OpenAI keys.

---

### P1-13 · S3 client
**Type:** Completed | **Est. Hours:** 4h | **Files:** `store/s3_client.py` (41 lines)

What was built:
- `list_s3_folder()`: list CSV/Excel files in S3 bucket/prefix
- `load_s3_folder()`: download + ingest each file into the structured + vector store
- IAM-compatible (no hardcoded credentials; falls back to environment/instance profile)

Why it took 4h: Straightforward but requires real AWS testing and pagination handling for large prefixes.

---

### P1-14 · LangGraph agent (7 tools + graph)
**Type:** Completed | **Est. Hours:** 20h | **Files:** `agent/graph.py` (132 lines), `agent/run.py` (85 lines), `agent/tools.py` (199 lines)

What was built:
- `StateGraph` with `AgentState` (annotated message list), `ToolNode`, conditional routing (`_should_continue`)
- 7 registered tools: `search_docs`, `get_metrics`, `chart_summary`, `run_qbr_report`, `get_master_slide_info`, `list_s3`, `load_s3`
- Multi-provider LLM selection (OpenAI gpt-4o-mini default, Anthropic as override)
- `run_agent_with_steps()`: returns (answer, steps) — steps power the "thinking" UI display
- System context injection: recent upload context, S3 instructions, filename pattern hints
- Token caps on tool outputs to control cost

Why it took 20h: LangGraph requires understanding its state machine model deeply. Tool registration, ToolNode integration, and conditional edge routing took several debugging cycles. Getting the agent to correctly choose `run_qbr_report` vs `search_docs` required prompt tuning.

---

### P1-15 · FastAPI application shell
**Type:** Completed | **Est. Hours:** 12h | **Files:** `app/main.py` (138 lines), `app/api/__init__.py`, `app/dependencies.py` (30 lines), `app/settings.py` (12 lines), `app/template_resolver.py` (58 lines)

What was built:
- FastAPI app with router composition
- Optional API key auth (`QBR_API_KEY` Bearer token or `X-API-Key` header)
- Custom OpenAPI schema with `QBR_PUBLIC_URL` server injection (for GPT Store)
- Ngrok skip-browser-warning middleware
- `template_resolver.py`: locate master `.potx` from local path or S3

Why it took 12h: Auth middleware, custom OpenAPI generation, and environment-aware URL injection all have edge cases that required testing in deployment-like conditions.

---

### P1-16 · Report API routes (upload, ask, download, review)
**Type:** Completed | **Est. Hours:** 14h | **Files:** `app/api/report_routes.py` (264 lines), `app/api/query_routes.py` (50 lines), `app/api/upload_routes.py` (116 lines)

What was built:
- `POST /upload`: multipart file upload → ingestion pipeline
- `POST /ask`: question → agent → answer + steps
- `GET /documents`, `GET /documents/{doc_id}`: document index
- `GET /download/deck/{brand_id}/{quarter}`: file streaming
- `GET /deck/link/{brand_id}/{quarter}`: shareable URL (for GPT Actions)
- `GET /insights/{brand_id}/{quarter}`: insights JSON for UI
- `GET/POST /reports/*`: full approve/deny/send/history/bulk workflow
- `POST /ingest`, `POST /upload/text`, `POST /upload/base64`: GPT Action aliases

Why it took 14h: 15+ endpoints, each with input validation, error handling, and auth. FileResponse streaming with correct Content-Disposition headers is non-trivial. The review workflow routes required careful coordination with the report state store.

**Epic QBR-E0B total: 82h**

---

## EPIC QBR-E0C — UI, Integrations & Docs
> `app/static/`, MCP, GPT Store, dashboard, Docker, docs

### P1-17 · Chat UI (index.html)
**Type:** Completed | **Est. Hours:** 20h | **Files:** `app/static/index.html` (1,017 lines)

What was built:
- Complete single-page chat interface in vanilla HTML/CSS/JS (no framework)
- Drag-and-drop file upload with progress indicator and column preview table
- Message bubbles (user + assistant) with markdown-lite rendering
- "Thinking" steps display: tool_start → tool_end → answer, with per-tool icons and labels
- Insight cards rendered after QBR generation (metric, delta, observation, action)
- Download deck button inline in the chat
- Session management (session_id cookie)
- Responsive layout foundation

Why it took 20h: A production-quality chat UI in pure JS is significantly more work than it looks. Async file upload with XHR, real-time step streaming, markdown rendering, insight card components — each piece requires careful state management without a framework.

---

### P1-18 · Claude MCP integration (stdio + SSE transports)
**Type:** Completed | **Est. Hours:** 12h | **Files:** `app/api/mcp_routes.py` (144 lines), `mcp_server.py`, `docs/gpt-store-and-claude-mcp-setup.md`

What was built:
- **SSE transport** (`/mcp/sse`): FastMCP mounted as Starlette sub-app, exposes all QBR tools to remote Claude
- **stdio transport** (`mcp_server.py`): standalone Python process for Claude Desktop
- Transport security: `Authorization: Bearer` check on SSE connections
- 6 MCP tools: `search_documents`, `analyze_metrics`, `generate_qbr_report`, `list_s3_folder`, `load_s3_folder`, `get_template_info`
- Full setup guide with Claude Desktop config JSON and claude.ai integration steps

Why it took 12h: The MCP SDK was relatively new; SSE transport setup required understanding the Starlette sub-app mounting pattern and session handling. Auth middleware for SSE (streaming) connections is different from regular HTTP auth.

---

### P1-19 · GPT Store Custom Actions
**Type:** Completed | **Est. Hours:** 8h | **Files:** OpenAPI schema in `app/main.py`, `docs/gpt-store-and-claude-mcp-setup.md`

What was built:
- OpenAPI schema auto-generated with GPT-compatible descriptions for every endpoint
- `QBR_PUBLIC_URL` injection into `servers[]` so ChatGPT can find the API
- `POST /upload/text` and `POST /upload/base64`: GPT-friendly upload without multipart
- JSON body aliases (`filename`, `content`, `content_base64`) for the many shapes GPT sends
- Full system instructions (copy-paste into GPT config) for the complete upload → review → generate flow

Why it took 8h: Testing with real ChatGPT Actions revealed several edge cases — GPT sends unexpected JSON key names, doesn't support multipart, and sometimes adds padding to base64. Each had to be handled.

---

### P1-20 · Streamlit overview dashboard
**Type:** Completed | **Est. Hours:** 10h | **Files:** `dashboard/overview.py` (345 lines)

What was built:
- Template governance tab: upload/replace master `.potx`, show last modified, preview fields
- Ingestion metrics tab: uploaded files, brand/quarter index, extracted metrics table
- Trend views tab: historical KPI snapshots visualized per brand
- Execution tab: run pipeline from UI with config inputs, live log output
- Insights log tab: view and download JSON/CSV insights logs per brand/quarter

Why it took 10h: Streamlit is fast to prototype but requires careful session state handling for multi-tab layouts, and connecting to the file-based stores required understanding all the path conventions.

---

### P1-21 · Docker + deployment infrastructure
**Type:** Completed | **Est. Hours:** 8h | **Files:** `Dockerfile`, `.env.example`, deployment docs

What was built:
- Multi-stage `Dockerfile` with Python 3.13, non-root user, `PYTHONPATH` setup
- `.env.example` with all documented env vars and inline comments
- Health check endpoint (`GET /health`) for deployment platform validation
- Deployment guides for Fly.io (`fly launch`), Railway, Render
- Port/binding configuration for each platform

Why it took 8h: Docker + Python packaging edge cases (chromadb native deps, pdfplumber system deps), getting the PYTHONPATH right for the module structure, and validating the health check flow on each platform.

---

### P1-22 · System documentation
**Type:** Completed | **Est. Hours:** 12h | **Files:** `docs/` (10+ markdown files, ~3,000 lines), `README.md`

What was built:
- `system-architecture.md`: C4 diagrams, container diagram, data flow, component dependency overview, deployment view
- `workflow-seven-steps.md`: full pipeline spec with AI vs no-AI classification
- `qbr-ai-agent-rebuild.md`: what was added, how to run it
- `qbr-ai-agent-restructure-review.md`: gap analysis and phased plan
- `agent-tool-definitions.md`, `database-schema.md`, `backend-folder-structure.md`
- `architecture-aws-lambda.md`: production scaling path
- `gpt-store-and-connectors.md`, `gpt-store-and-claude-mcp-setup.md`: integration guides
- `README.md`: quick start, all usage modes, config reference

Why it took 12h: Good documentation takes as long as writing good code. Mermaid diagrams, accurate cross-references between docs, and making the README genuinely useful (not just a boilerplate) all take real time.

**Epic QBR-E0C total: 70h**

---

## Phase 1 Summary

| Sub-Epic | Description | Files | Lines | Hours |
|----------|-------------|-------|-------|-------|
| QBR-E0A | Core 7-step pipeline | 12 | 1,708 | **103h** |
| QBR-E0B | Agent, API & store layer | 30 | ~2,700 | **82h** |
| QBR-E0C | UI, integrations & docs | 15+ | ~2,100 | **70h** |
| **Phase 1 Total** | | **57 files** | **6,529 lines** | **255h** |

> **255h ≈ 8–9 sprints** at one developer doing ~30 focused hours/sprint.
> This was a full product built from scratch — pipeline, agent, API, UI, MCP, GPT Store, dashboard, Docker, and docs.

---

### Phase 1 hour breakdown by category

| Category | Hours | % of total |
|----------|-------|-----------|
| AI/LLM work (P1-04, P1-06, P1-14) | 52h | 20% |
| Pipeline business logic (P1-02 to P1-09) | 73h | 29% |
| API & store layer (P1-11 to P1-16) | 48h | 19% |
| UI & chat interface (P1-17) | 20h | 8% |
| Integrations (P1-18, P1-19) | 20h | 8% |
| Infrastructure & docs (P1-21, P1-22) | 20h | 8% |
| Foundation (P1-01, P1-10, P1-20) | 22h | 8% |

---

---

# EPIC QBR-E1 — Data Ingestion & Parsing

> **Goal:** Make the ingestion pipeline robust across all supported file formats with unified schema, validation feedback, and batch upload support.
> **Phase:** 2 | **Priority:** High | **Labels:** `ingestion` `backend`

---

### QBR-101 · Multi-sheet Excel ingestion with auto-sheet detection
**Type:** Story | **Points:** 3 | **Est. Hours:** 5h | **Phase:** 2

**User story:**
> As an account manager, I want to upload a multi-sheet Excel workbook so the system automatically identifies which sheet contains the quarterly metrics data.

**Acceptance criteria:**
- [ ] Parser inspects all sheets and scores each against known KPI column names from `field_mapping.yaml`
- [ ] Highest-scoring sheet is selected automatically; others are ignored unless explicitly named
- [ ] If no sheet scores above threshold, return a 400 with the list of sheet names so the user can choose
- [ ] Extracted metrics retain the sheet name in metadata
- [ ] Unit test: `test_excel_multisheet_auto_detect.py`

**Technical notes:**
- File: `parsers/excel_parser.py` — add `_find_best_sheet()` method
- Config: `config/field_mapping.yaml` — add `sheet_detection_threshold: 0.4`
- Branch: `story/QBR-101-excel-multisheet-autodetect`

---

### QBR-102 · PDF table extraction for metrics data
**Type:** Story | **Points:** 5 | **Est. Hours:** 10h | **Phase:** 2

**User story:**
> As an account manager, I want to upload a PDF performance report and have the system extract the metrics tables so I don't need to manually copy data into a CSV.

**Acceptance criteria:**
- [ ] `pdfplumber` extracts all tables from the PDF
- [ ] Each table is scored against KPI column names; best-matching table is used
- [ ] Extracted rows are normalized through `field_mapping.yaml` same as CSV
- [ ] Non-table text is stored as document text for vector search
- [ ] Returns error message if no table with recognized KPI columns is found
- [ ] Unit test: `test_pdf_table_extraction.py`

**Technical notes:**
- File: `parsers/pdf_parser.py` — add table extraction logic
- Dependency: `pdfplumber` already in `requirements.txt`
- Branch: `story/QBR-102-pdf-table-extraction`

---

### QBR-103 · Ingestion pipeline unified schema v2 + field mapping
**Type:** Story | **Points:** 3 | **Est. Hours:** 10h | **Phase:** 2

**User story:**
> As a developer, I want all parsers (CSV, Excel, PDF, PPT) to produce a validated `ExtractedDocument` with a common schema v2 so downstream pipeline steps and vector indexing consume a single format.

**Acceptance criteria:**
- [ ] `parsers/schemas.py` defines `ExtractedDocumentV2` with required fields: `doc_id`, `brand_id`, `quarter`, `source_format`, `rows`, `text_chunks`, `metadata`
- [ ] All parsers upgraded to emit `ExtractedDocumentV2`
- [ ] `ingestion_pipeline.py` validates schema before persisting to structured store
- [ ] Backward-compat shim for any existing `ExtractedDocument` consumers
- [ ] Unit test: `test_schema_v2_validation.py`

**Technical notes:**
- File: `parsers/schemas.py`, `parsers/ingestion_pipeline.py`
- Branch: `story/QBR-103-schema-v2-unified`

---

### QBR-104 · Ingestion error handling & user-facing validation feedback
**Type:** Story | **Points:** 2 | **Est. Hours:** 5h | **Phase:** 2

**User story:**
> As an account manager, I want to receive clear, actionable error messages when an upload fails (wrong format, missing columns, unrecognized brand) so I know exactly what to fix.

**Acceptance criteria:**
- [ ] Upload endpoint returns structured error body: `{ "error": "...", "hint": "...", "detected_columns": [...] }`
- [ ] Parser exceptions are caught and translated to user-friendly messages
- [ ] Missing required columns list is included in the response
- [ ] HTTP 400 for validation errors, 422 for schema errors, 500 only for true server faults
- [ ] Integration test: `test_upload_validation_errors.py`

**Technical notes:**
- File: `app/api/upload_routes.py`, `parsers/ingestion_pipeline.py`
- Branch: `story/QBR-104-ingestion-error-handling`

---

### QBR-105 · Batch upload endpoint (multiple files in one request)
**Type:** Story | **Points:** 3 | **Est. Hours:** 6h | **Phase:** 2

**User story:**
> As an account manager managing multiple brands, I want to upload several data files at once and get back a summary of what was ingested, so I can prepare QBRs for all brands in one action.

**Acceptance criteria:**
- [ ] `POST /upload/batch` accepts `multipart/form-data` with multiple `file` fields (up to 20)
- [ ] Each file is parsed and indexed independently; results returned as array
- [ ] Partial success allowed: failures reported per-file without failing the whole batch
- [ ] Total brand/quarters ingested summarized in response body
- [ ] Integration test: `test_batch_upload.py`

**Technical notes:**
- File: `app/api/upload_routes.py` — add `batch_upload` handler
- Branch: `story/QBR-105-batch-upload`

---

---

# EPIC QBR-E2 — AI Reasoning Engine

> **Goal:** Improve the quality, configurability, and cost-efficiency of AI inference in Steps 2–5 of the pipeline.
> **Phase:** 2 | **Priority:** High | **Labels:** `ai` `pipeline`

---

### QBR-201 · Multi-model routing: OpenAI / Anthropic / Bedrock via env switch
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

**User story:**
> As a developer deploying to production, I want to switch the reasoning model between OpenAI, Anthropic, and AWS Bedrock using a single environment variable so we can optimize for cost and compliance per environment.

**Acceptance criteria:**
- [ ] `config/ai_config.yaml` supports: `provider: openai | anthropic | bedrock`, `model_id`, `max_tokens`, `temperature`
- [ ] `reasoning_adapter.py` reads provider from config and instantiates the correct client
- [ ] Bedrock path uses `boto3.client("bedrock-runtime")` with Converse API
- [ ] Dev fallback (no API key) still works and is tested
- [ ] Env vars: `QBR_REASONING_PROVIDER`, `QBR_REASONING_MODEL_ID`, `AWS_REGION`
- [ ] Unit test: `test_reasoning_provider_switch.py`

**Technical notes:**
- File: `qbr_agent/reasoning_adapter.py`, `config/ai_config.yaml`
- Branch: `story/QBR-201-multi-model-routing`

---

### QBR-202 · Step 3 prompt improvements for insight quality
**Type:** Story | **Points:** 3 | **Est. Hours:** 8h | **Phase:** 2

**User story:**
> As a business analyst, I want the AI-generated insights to include specific percentage changes, business context, and recommended action items — not just observations — so the QBR deck is immediately useful to clients.

**Acceptance criteria:**
- [ ] Prompt template updated to require: observation, magnitude (% delta), business interpretation, and recommended action
- [ ] Insights include confidence score (high/medium/low) based on data completeness
- [ ] Output schema validated: each insight has `metric`, `observation`, `delta`, `context`, `action`, `confidence`
- [ ] A/B test prompt stored separately in `config/prompts/step3_v2.yaml`
- [ ] Unit test: `test_insight_schema_validation.py`

**Technical notes:**
- File: `qbr_agent/reasoning_adapter.py`, new `config/prompts/step3_v2.yaml`
- Branch: `story/QBR-202-step3-prompt-improvements`

---

### QBR-203 · Step 2 DQ AI interpretation messages
**Type:** Story | **Points:** 2 | **Est. Hours:** 5h | **Phase:** 2

**User story:**
> As an account manager, I want data quality issues explained in plain English — not just flagged as errors — so I can quickly understand whether an anomaly is a data problem or a real business signal.

**Acceptance criteria:**
- [ ] Each DQ anomaly generates an AI-written plain-language message: "GMV dropped 42% vs. prior quarter. This may be seasonality or a real decline — verify with the client."
- [ ] Messages are stored in `ExtractedDocument.dq_flags` array
- [ ] DQ summary shown in chat response after upload
- [ ] Max 3 DQ messages per upload (avoid token overrun)
- [ ] Unit test: `test_dq_ai_messages.py`

**Technical notes:**
- File: `qbr_agent/pipeline.py` Step 2 section, `parsers/ingestion_pipeline.py`
- Branch: `story/QBR-203-dq-ai-messages`

---

### QBR-204 · Historical trend callouts with AI interpretation
**Type:** Story | **Points:** 4 | **Est. Hours:** 10h | **Phase:** 2

**User story:**
> As a client, I want the QBR deck to include AI-written callout text that explains what changed quarter-over-quarter — not just the number — so the deck tells a coherent story.

**Acceptance criteria:**
- [ ] Step 4 AI callouts generated for: QoQ spikes (>15%), drops (>10%), consecutive trends (3+ quarters)
- [ ] Callouts distinguish between definition changes and genuine performance shifts
- [ ] Each callout maps to a specific slide and metric
- [ ] Callouts stored in `insights_log` under `trend_callouts` key
- [ ] Unit test: `test_trend_callout_generation.py`

**Technical notes:**
- File: `qbr_agent/pipeline.py` Step 4 section
- Branch: `story/QBR-204-trend-callouts`

---

### QBR-205 · Narrative tone configuration (executive vs. analyst mode)
**Type:** Story | **Points:** 3 | **Est. Hours:** 6h | **Phase:** 2

**User story:**
> As an account manager, I want to choose between "Executive" (concise, impact-first) and "Analyst" (detailed, data-rich) narrative tone so the deck matches the audience.

**Acceptance criteria:**
- [ ] `POST /ask` and `run_qbr_report` tool accept `narrative_tone: executive | analyst` parameter
- [ ] Step 5 prompt branches on tone: executive = 1-sentence per insight, analyst = 3-sentence with data references
- [ ] Tone config stored in `qbr_outline.yaml` as `default_tone`
- [ ] Integration test: `test_narrative_tone_switching.py`

**Technical notes:**
- File: `qbr_agent/pipeline.py` Step 5, `config/qbr_outline.yaml`, `agent/tools.py`
- Branch: `story/QBR-205-narrative-tone-config`

---

---

# EPIC QBR-E3 — Agent Memory & Context

> **Goal:** Give the LangGraph agent persistent memory of past QBRs, company goals, and conversation history so it can give coherent, contextual answers across sessions.
> **Phase:** 2 | **Priority:** High | **Labels:** `agent` `memory`

---

### QBR-301 · In-session conversation memory (LangGraph checkpointer)
**Type:** Story | **Points:** 5 | **Est. Hours:** 8h | **Phase:** 2

**User story:**
> As a user chatting with the agent, I want it to remember what I said earlier in the conversation — like which brand we're discussing — so I don't have to repeat myself with every message.

**Acceptance criteria:**
- [ ] LangGraph `MemorySaver` checkpointer added to `agent/graph.py`
- [ ] `POST /ask` accepts optional `session_id`; same session_id reuses same thread
- [ ] Agent can answer "what was the revenue I mentioned?" referencing earlier message
- [ ] Session history stored in `data_store/sessions/{session_id}.json`
- [ ] Sessions expire after 24h (cleanup job or TTL)
- [ ] Integration test: `test_agent_session_memory.py`

**Technical notes:**
- File: `agent/graph.py`, `agent/run.py`, `app/api/upload_routes.py`
- Branch: `story/QBR-301-agent-session-memory`

---

### QBR-302 · Past QBR summaries as persistent agent context
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 2

**User story:**
> As a user, I want the agent to automatically reference last quarter's QBR insights when I ask questions about a brand, so the conversation is always grounded in historical context.

**Acceptance criteria:**
- [ ] After each report generation, a structured summary (brand, quarter, top 5 insights, key metrics) is stored in `data_store/qbr_summaries/{brand_id}.json`
- [ ] Agent `get_metrics` tool loads and prepends the summary to its context for the brand
- [ ] Summary is indexed in ChromaDB so `search_docs` can retrieve it
- [ ] Max 4 prior quarters stored per brand (configurable)
- [ ] Unit test: `test_qbr_summary_storage.py`

**Technical notes:**
- File: `agent/tools.py`, `store/structured.py`, `qbr_agent/pipeline.py` (Step 7 extended)
- Branch: `story/QBR-302-past-qbr-summaries`

---

### QBR-303 · Company goals storage and retrieval tool
**Type:** Story | **Points:** 4 | **Est. Hours:** 6h | **Phase:** 2

**User story:**
> As an account manager, I want to store a brand's annual goals (e.g. "Grow GMV by 20% YoY", "Reduce CAC by 15%") so the agent can reference them when generating insights and recommending actions.

**Acceptance criteria:**
- [ ] `POST /brands/{brand_id}/goals` stores free-text goals in `data_store/goals/{brand_id}.json`
- [ ] Goals are indexed in ChromaDB for semantic retrieval
- [ ] New LangGraph tool `get_brand_goals(brand_id)` added to agent
- [ ] Step 3 reasoning prompt includes goals in context when available
- [ ] Integration test: `test_brand_goals_workflow.py`

**Technical notes:**
- File: `app/api/` (new `brand_routes.py`), `agent/tools.py`, `agent/graph.py`
- Branch: `story/QBR-303-company-goals-storage`

---

### QBR-304 · Multi-turn follow-up question support
**Type:** Story | **Points:** 3 | **Est. Hours:** 4h | **Phase:** 2

**User story:**
> As a user, I want to ask follow-up questions like "Why?" or "Drill down on that metric" after the agent gives an answer, and have it understand the context without me repeating myself.

**Acceptance criteria:**
- [ ] Agent passes full message history to LLM on each turn (already via LangGraph, but needs session persistence wired through)
- [ ] Chat UI sends `session_id` cookie/header on every message
- [ ] Follow-up questions tested: "Tell me more", "What caused that?", "Show me the trend" all work without re-stating brand/quarter
- [ ] Integration test: `test_multi_turn_followup.py`

**Technical notes:**
- File: `agent/run.py`, `app/static/index.html`, `app/api/upload_routes.py`
- Depends on: QBR-301
- Branch: `story/QBR-304-multi-turn-followup`

---

---

# EPIC QBR-E4 — Report Output & Delivery

> **Goal:** Expand report output formats and deliver a complete review-to-send workflow with notifications.
> **Phase:** 2 | **Priority:** Medium | **Labels:** `reports` `workflow`

---

### QBR-401 · PDF export endpoint
**Type:** Story | **Points:** 5 | **Est. Hours:** 12h | **Phase:** 2

**User story:**
> As an account manager, I want to download the QBR as a PDF so I can share it via email without requiring the recipient to have PowerPoint.

**Acceptance criteria:**
- [ ] `GET /download/pdf/{brand_id}/{quarter}` converts the latest `.pptx` to PDF
- [ ] Primary: use `unoconv` / LibreOffice in Docker container (headless) for high-fidelity conversion
- [ ] Fallback: generate a PDF report directly from insights data using `reportlab` if LibreOffice unavailable
- [ ] Response sets `Content-Type: application/pdf` and correct `Content-Disposition`
- [ ] Dockerfile updated to include LibreOffice headless
- [ ] Integration test: `test_pdf_export.py`

**Technical notes:**
- File: `app/api/report_routes.py`, `Dockerfile`
- Branch: `story/QBR-401-pdf-export`

---

### QBR-402 · Report review UI panel in chat
**Type:** Story | **Points:** 5 | **Est. Hours:** 12h | **Phase:** 2

**User story:**
> As an account manager, I want the chat UI to show a review panel after a report is generated — with Approve, Deny, and Send buttons — so I can complete the delivery workflow without leaving the chat.

**Acceptance criteria:**
- [ ] After `run_qbr_report` returns, chat UI renders a card with: deck preview thumbnail, Approve / Deny / Send buttons
- [ ] Buttons call `POST /reports/{id}/approve`, `/deny`, `/send` respectively
- [ ] Status badge updates in real-time after action
- [ ] Review panel is dismissible
- [ ] Integration test: `test_report_review_ui_flow.py`

**Technical notes:**
- File: `app/static/index.html` (JS report card component)
- Branch: `story/QBR-402-report-review-ui`

---

### QBR-403 · Email notification for report review requests
**Type:** Story | **Points:** 3 | **Est. Hours:** 6h | **Phase:** 2

**User story:**
> As an account manager, I want to receive an email when a QBR report is ready for review, so I don't need to check the app manually.

**Acceptance criteria:**
- [ ] When `run_qbr_report` completes, send email to `REVIEW_EMAIL` env var
- [ ] Email includes: brand name, quarter, download link, Approve / Deny action buttons (deep links back to app)
- [ ] Uses SMTP (configurable: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`)
- [ ] Gracefully skips email if `REVIEW_EMAIL` not set (log warning, don't fail)
- [ ] Unit test: `test_email_notification.py` (mock SMTP)

**Technical notes:**
- File: new `services/email_service.py`, `qbr_agent/pipeline.py` (hook after Step 6)
- Branch: `story/QBR-403-email-notification`

---

### QBR-404 · Report versioning & history endpoint
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

**User story:**
> As an account manager, I want to see all previously generated versions of a brand's QBR deck so I can access or re-send any prior version.

**Acceptance criteria:**
- [ ] `GET /reports/history/{brand_id}` returns list of all generated reports sorted by timestamp
- [ ] Each entry includes: `report_id`, `quarter`, `generated_at`, `status`, `deck_filename`, `download_url`
- [ ] Versioned decks stored with timestamp suffix (already done in naming: `{brand}_{quarter}_{ts}.pptx`)
- [ ] `GET /reports/history/{brand_id}/{quarter}` filters by quarter
- [ ] Integration test: `test_report_history.py`

**Technical notes:**
- File: `app/api/report_routes.py`, `store/report_state.py`
- Branch: `story/QBR-404-report-versioning`

---

### QBR-405 · Bulk report approval and send actions
**Type:** Story | **Points:** 3 | **Est. Hours:** 5h | **Phase:** 3

**User story:**
> As a team lead managing 20+ brands, I want to approve and send multiple QBR reports in one action so I can complete the end-of-quarter delivery efficiently.

**Acceptance criteria:**
- [ ] `POST /reports/bulk-approve` accepts `{ "report_ids": [...] }` and approves all
- [ ] `POST /reports/bulk-send` approves and sends all in one call
- [ ] Partial success: returns per-report status array
- [ ] Rate-limited to 50 reports per request
- [ ] Integration test: `test_bulk_report_actions.py`

**Technical notes:**
- File: `app/api/report_routes.py`
- Branch: `story/QBR-405-bulk-report-actions`

---

---

# EPIC QBR-E5 — Infrastructure & Scale

> **Goal:** Replace file-based storage with PostgreSQL, move artifacts to S3, add async background workers, and implement production auth.
> **Phase:** 3 | **Priority:** High (for production) | **Labels:** `infra` `scale`

---

### QBR-501 · PostgreSQL migration for structured store
**Type:** Story | **Points:** 8 | **Est. Hours:** 24h | **Phase:** 3

**User story:**
> As a developer, I want all extracted documents, metrics, and report records stored in PostgreSQL so the system can support multiple concurrent users and survive process restarts.

**Acceptance criteria:**
- [ ] `store/db.py` using SQLAlchemy async with `asyncpg` driver
- [ ] Tables: `documents`, `extracted_metrics`, `reports`, `send_log`, `qbr_summaries`
- [ ] Migration scripts using Alembic: `alembic upgrade head`
- [ ] `store/structured.py` refactored to use DB backend (JSON file backend kept as `STORE_BACKEND=file` fallback)
- [ ] Env var: `DATABASE_URL=postgresql+asyncpg://user:pass@host/dbname`
- [ ] Integration test: `test_postgres_store.py` (using `testcontainers`)

**Technical notes:**
- File: new `store/db.py`, `store/migrations/`, updated `store/structured.py`
- Branch: `story/QBR-501-postgres-store`

---

### QBR-502 · S3 artifact storage for generated decks and insights logs
**Type:** Story | **Points:** 5 | **Est. Hours:** 8h | **Phase:** 3

**User story:**
> As a developer, I want generated PPTX decks, PDF exports, and insights logs uploaded to S3 automatically so they're durable, shareable via signed URLs, and not lost on server restart.

**Acceptance criteria:**
- [ ] After pipeline Step 6, deck is uploaded to `s3://{QBR_BUCKET}/decks/{brand}/{quarter}/{filename}`
- [ ] After Step 7, insights log uploaded to `s3://{QBR_BUCKET}/logs/{brand}/{quarter}/`
- [ ] Download endpoints generate pre-signed S3 URLs (expiry: 1h) when `QBR_BUCKET` env var is set
- [ ] Local file fallback when `QBR_BUCKET` not set (existing behavior preserved)
- [ ] Integration test: `test_s3_artifact_storage.py` (mock S3 via `moto`)

**Technical notes:**
- File: `store/s3_client.py` (extend), `qbr_agent/pipeline.py`, `app/api/report_routes.py`
- Branch: `story/QBR-502-s3-artifact-storage`

---

### QBR-503 · Background job queue for long-running pipeline (Celery + Redis)
**Type:** Story | **Points:** 8 | **Est. Hours:** 20h | **Phase:** 3

**User story:**
> As a user, I want the QBR generation to run in the background and notify me when it's done, so the chat doesn't hang or time out on large reports.

**Acceptance criteria:**
- [ ] `POST /ask` with QBR generation intent returns immediately: `{ "job_id": "...", "status": "queued" }`
- [ ] Celery worker processes pipeline asynchronously
- [ ] `GET /jobs/{job_id}` returns job status: `queued | running | completed | failed`
- [ ] On completion, chat UI receives SSE event and displays download link
- [ ] `docker-compose.yml` includes Redis + Celery worker services
- [ ] Integration test: `test_background_pipeline.py`

**Technical notes:**
- File: new `workers/pipeline_worker.py`, `workers/celery_app.py`, `docker-compose.yml`, `app/api/job_routes.py`
- Branch: `story/QBR-503-background-job-queue`

---

### QBR-504 · JWT authentication & user management
**Type:** Story | **Points:** 6 | **Est. Hours:** 14h | **Phase:** 3

**User story:**
> As a team admin, I want account managers to log in with a username and password, and have their sessions expire, so the QBR API is protected in production.

**Acceptance criteria:**
- [ ] `POST /auth/login` issues a JWT (HS256, 8h expiry)
- [ ] Protected endpoints require `Authorization: Bearer <token>`
- [ ] `POST /auth/register` for initial user setup (admin-only)
- [ ] Users stored in PostgreSQL `users` table with bcrypt-hashed passwords
- [ ] `QBR_API_KEY` simple auth still supported as alternative for integrations
- [ ] Integration test: `test_jwt_auth.py`

**Technical notes:**
- File: new `app/api/auth_routes.py`, `store/user_store.py`, updated `app/dependencies.py`
- Branch: `story/QBR-504-jwt-auth`

---

### QBR-505 · CI/CD pipeline: GitHub Actions → Docker → Fly.io
**Type:** Story | **Points:** 5 | **Est. Hours:** 8h | **Phase:** 3

**User story:**
> As a developer, I want every push to `main` to automatically run tests and deploy to Fly.io so releases are automated and reliable.

**Acceptance criteria:**
- [ ] `.github/workflows/ci.yml`: lint (ruff) → test (pytest) → build Docker image
- [ ] `.github/workflows/deploy.yml`: on merge to main → deploy to Fly.io via `flyctl`
- [ ] Tests run in under 3 minutes on GitHub Actions
- [ ] Failed tests block the deploy
- [ ] Secrets stored as GitHub Actions secrets: `FLY_API_TOKEN`, `OPENAI_API_KEY`

**Technical notes:**
- File: new `.github/workflows/ci.yml`, `.github/workflows/deploy.yml`
- Branch: `story/QBR-505-ci-cd-pipeline`

---

---

# EPIC QBR-E6 — Dashboard & UX

> **Goal:** Improve the chat UI and Streamlit dashboard with real-time pipeline progress, insight cards, and portfolio views.
> **Phase:** 2–3 | **Priority:** Medium | **Labels:** `frontend` `ux`

---

### QBR-601 · Chat UI insight cards after report generation
**Type:** Story | **Points:** 4 | **Est. Hours:** 6h | **Phase:** 2

**User story:**
> As a user, I want to see a visual summary of the top insights immediately after a QBR report is generated — without having to download the deck first — so I can quickly validate the content.

**Acceptance criteria:**
- [ ] After report generation, chat UI fetches `GET /insights/{brand_id}/{quarter}` and renders insight cards
- [ ] Each card shows: metric name, trend arrow (↑/↓), delta %, observation, action
- [ ] Summary row shows total metrics analyzed and quarter period
- [ ] Download deck button prominently below cards
- [ ] Integration test: `test_insight_cards_render.py`

**Technical notes:**
- File: `app/static/index.html` (JS insight card components)
- Branch: `story/QBR-601-insight-cards`

---

### QBR-602 · Real-time pipeline progress via SSE
**Type:** Story | **Points:** 6 | **Est. Hours:** 14h | **Phase:** 3

**User story:**
> As a user, I want to see a step-by-step progress bar as the QBR pipeline runs (Ingesting... Analyzing... Building deck...) so I know the system is working and how long to wait.

**Acceptance criteria:**
- [ ] `GET /reports/{job_id}/progress` serves Server-Sent Events stream
- [ ] Pipeline emits events: `step_start`, `step_complete`, `pipeline_done`, `pipeline_error`
- [ ] Chat UI shows animated progress bar updating in real-time
- [ ] On `pipeline_done`, progress bar completes and download link appears
- [ ] On `pipeline_error`, error message shown with retry button
- [ ] Depends on: QBR-503 (background queue)

**Technical notes:**
- File: `app/api/job_routes.py` (SSE endpoint), `workers/pipeline_worker.py` (emit events), `app/static/index.html`
- Branch: `story/QBR-602-pipeline-progress-sse`

---

### QBR-603 · Multi-brand portfolio overview dashboard
**Type:** Story | **Points:** 5 | **Est. Hours:** 10h | **Phase:** 3

**User story:**
> As a team lead, I want a dashboard page that shows all brands, their latest QBR status (draft / pending / approved / sent), and key metrics at a glance.

**Acceptance criteria:**
- [ ] `GET /dashboard` serves a portfolio overview page (or Streamlit page at `/streamlit`)
- [ ] Each brand card shows: brand name, latest quarter, status badge, top metric delta, and action button
- [ ] Sortable by: status, quarter, brand name
- [ ] Filterable by: status
- [ ] Updates without page refresh (polling every 30s or SSE)

**Technical notes:**
- File: `dashboard/overview.py` or new `app/static/dashboard.html`
- Branch: `story/QBR-603-portfolio-dashboard`

---

### QBR-604 · Trend chart rendering in chat UI
**Type:** Story | **Points:** 5 | **Est. Hours:** 10h | **Phase:** 3

**User story:**
> As a user, I want to see inline trend charts in the chat after asking "Show me the GMV trend for BRAND123" so I can visually inspect the data without downloading the deck.

**Acceptance criteria:**
- [ ] Agent `chart_summary` tool generates a Chart.js-compatible data structure
- [ ] New endpoint `POST /charts/inline` accepts metrics data and returns rendered SVG or base64 PNG
- [ ] Chat UI renders the chart inline in the message bubble
- [ ] Supports: line chart (trend), bar chart (comparison), sparkline (summary)

**Technical notes:**
- File: `agent/tools.py`, new `app/api/chart_routes.py`, `app/static/index.html`
- Branch: `story/QBR-604-inline-trend-charts`

---

### QBR-605 · Mobile-responsive chat UI + dark mode
**Type:** Story | **Points:** 4 | **Est. Hours:** 6h | **Phase:** 3

**User story:**
> As an account manager reviewing QBRs on my phone, I want the chat UI to be usable on mobile with proper layout and a dark mode option.

**Acceptance criteria:**
- [ ] Chat UI uses CSS grid/flexbox responsive layout (no horizontal scroll on 375px width)
- [ ] Message bubbles, upload button, and insight cards all reflow correctly on mobile
- [ ] Dark mode toggle stored in `localStorage`
- [ ] Dark/light CSS variables defined; no hardcoded colors

**Technical notes:**
- File: `app/static/index.html` (CSS refactor)
- Branch: `story/QBR-605-responsive-dark-mode`

---

---

# EPIC QBR-E7 — Integrations & Connectors

> **Goal:** Extend QBR Creator to integrate with the tools account managers already use — Slack, email, Zapier, and data warehouses.
> **Phase:** 4 | **Priority:** Medium | **Labels:** `integrations`

---

### QBR-701 · Zapier / n8n webhook trigger for new reports
**Type:** Story | **Points:** 3 | **Est. Hours:** 6h | **Phase:** 4

**User story:**
> As an operations manager, I want a webhook fired when a QBR report is ready so I can trigger downstream Zapier/n8n automations (e.g. create a Salesforce activity, send a Slack message).

**Acceptance criteria:**
- [ ] `WEBHOOK_URL` env var; when set, POST to it on pipeline completion with payload: `{ brand_id, quarter, status, download_url }`
- [ ] Webhook retry logic: 3 attempts with exponential backoff on failure
- [ ] Webhook secret signing: `X-QBR-Signature` header (HMAC-SHA256)
- [ ] `GET /webhooks/test` endpoint to validate connectivity
- [ ] Unit test: `test_webhook_trigger.py`

**Technical notes:**
- File: new `services/webhook_service.py`, `qbr_agent/pipeline.py`
- Branch: `story/QBR-701-webhook-trigger`

---

### QBR-702 · Slack notification integration
**Type:** Story | **Points:** 4 | **Est. Hours:** 8h | **Phase:** 4

**User story:**
> As an account manager, I want a Slack message when my QBR is ready for review, with quick Approve and Download buttons, so I can action it directly from Slack.

**Acceptance criteria:**
- [ ] `SLACK_BOT_TOKEN` + `SLACK_CHANNEL_ID` env vars
- [ ] On report completion, send Block Kit message with: brand name, quarter, top insight, Approve button (deep link), Download button
- [ ] On approve/deny, update the Slack message with the new status
- [ ] Gracefully skips when Slack vars not set
- [ ] Unit test: `test_slack_notification.py` (mock Slack API)

**Technical notes:**
- File: new `services/slack_service.py`
- Branch: `story/QBR-702-slack-notification`

---

### QBR-703 · GPT Store action schema improvements & error messages
**Type:** Story | **Points:** 2 | **Est. Hours:** 3h | **Phase:** 4

**User story:**
> As a GPT Store user, I want clearer, friendlier error messages when uploads or report generation fail so I'm not confused by raw API errors.

**Acceptance criteria:**
- [ ] All API error responses include a `user_message` field with a plain-English explanation
- [ ] OpenAPI descriptions updated for all endpoints with accurate parameter docs
- [ ] `POST /upload/text` returns column preview on success
- [ ] 401/403 errors return instructions on how to re-authenticate

**Technical notes:**
- File: `app/api/upload_routes.py`, `app/api/report_routes.py`
- Branch: `story/QBR-703-gpt-store-improvements`

---

### QBR-704 · Snowflake / BigQuery data source connector
**Type:** Story | **Points:** 8 | **Est. Hours:** 28h | **Phase:** 4

**User story:**
> As a data engineer, I want to connect QBR Creator directly to our Snowflake warehouse so report data is always pulled fresh — no manual CSV exports required.

**Acceptance criteria:**
- [ ] `POST /connectors/snowflake/query` accepts a SQL query, executes via `snowflake-connector-python`, and ingests results
- [ ] `POST /connectors/bigquery/query` same for BigQuery via `google-cloud-bigquery`
- [ ] Connector config stored per brand in `data_store/connectors/{brand_id}.json`
- [ ] Credentials stored encrypted (AES-256-GCM) at rest
- [ ] Integration test: `test_snowflake_connector.py` (mock)

**Technical notes:**
- File: new `services/warehouse_connector.py`, `app/api/connector_routes.py`
- Branch: `story/QBR-704-warehouse-connectors`

---

### QBR-705 · Notion page sync for insights log
**Type:** Story | **Points:** 5 | **Est. Hours:** 10h | **Phase:** 4

**User story:**
> As an account manager using Notion, I want the QBR insights log automatically synced to a Notion page after generation so my team can view and comment on insights in our existing workspace.

**Acceptance criteria:**
- [ ] `NOTION_API_KEY` + `NOTION_DB_ID` env vars
- [ ] On report completion, creates/updates a Notion page in the specified database with: brand, quarter, insights table, download link, status
- [ ] Sync is idempotent (update existing page if already exists for that brand+quarter)
- [ ] Gracefully skips when Notion vars not set
- [ ] Unit test: `test_notion_sync.py` (mock Notion API)

**Technical notes:**
- File: new `services/notion_service.py`
- Branch: `story/QBR-705-notion-sync`

---

---

## Hour Estimation Methodology

### What the hours include
Each estimate covers: **coding + unit/integration tests + debugging + PR-ready polish.**
They do NOT include: design/architecture discussions, code review, deployment verification, or stakeholder feedback loops (add ~20% for those).

### Estimation multipliers applied
| Category | Multiplier vs. naive "coding only" | Reason |
|----------|------------------------------------|--------|
| Simple API/CRUD stories | 1.5–2× | Testing + edge cases |
| AI/prompt engineering stories | 2.5–3× | LLM iteration is unpredictable |
| Infrastructure stories (DB, workers, auth) | 3–4× | Setup, migration, async complexity |
| UI stories (frontend components) | 2–2.5× | Cross-browser, state management, CSS |
| Integration stories (Slack, S3, Notion) | 2–2.5× | Third-party API quirks + mocking |

---

## Revised Hour Estimates (Realistic)

| Ticket | Original | **Revised** | Reason for change |
|--------|----------|-------------|-------------------|
| QBR-101 · Excel multisheet | 3h | **5h** | Real file edge cases + tests |
| QBR-102 · PDF table extraction | 5h | **10h** | pdfplumber unreliable on complex PDFs; multiple format testing |
| QBR-103 · Schema v2 unified | 4h | **10h** | Migrating 5+ parsers + backward-compat + integration tests across pipeline |
| QBR-104 · Ingestion error handling | 3h | **5h** | Thorough test coverage across all error paths |
| QBR-105 · Batch upload | 4h | **6h** | Multipart edge cases + partial-success logic |
| QBR-201 · Multi-model routing | 3h | **10h** | Bedrock Converse API setup + 3-provider test matrix + dev fallback |
| QBR-202 · Step 3 prompt improvements | 3h | **8h** | Prompt iteration requires multiple LLM call cycles + output evaluation |
| QBR-203 · DQ AI messages | 2h | **5h** | LLM call wiring + mock tests + DQ threshold tuning |
| QBR-204 · Historical trend callouts | 4h | **10h** | Complex pipeline Step 4 modification + QoQ data fixtures for tests |
| QBR-205 · Narrative tone config | 3h | **6h** | Threading param through agent → tools → pipeline → Step 5 prompt |
| QBR-301 · Agent session memory | 5h | **8h** | Session expiry + multi-turn correctness testing |
| QBR-302 · Past QBR summaries | 4h | **8h** | ChromaDB indexing edge cases + agent tool wiring + context window limits |
| QBR-303 · Company goals storage | 4h | **6h** | Well-scoped; ChromaDB + tool integration tested |
| QBR-304 · Multi-turn follow-up | 3h | **4h** | Depends on QBR-301; mostly UI session_id wiring |
| QBR-401 · PDF export | 6h | **12h** | Docker LibreOffice image size + cross-platform PDF fidelity testing |
| QBR-402 · Report review UI panel | 5h | **12h** | Complete JS component: async state, buttons, real-time badge updates |
| QBR-403 · Email notification | 4h | **6h** | HTML email rendering + SMTP mock + edge cases (missing env vars) |
| QBR-404 · Report versioning | 3h | **4h** | File scan + structured response; well-scoped |
| QBR-405 · Bulk approve/send | 3h | **5h** | Loop over existing logic + rate-limit + partial success |
| QBR-501 · **PostgreSQL migration** | ~~8h~~ | **24h** | 5 new models + Alembic + async refactor of `store/structured.py` used everywhere + testcontainers CI setup. **This is 3 days minimum.** |
| QBR-502 · S3 artifact storage | 5h | **8h** | S3 upload + signed URL + moto mock tests |
| QBR-503 · **Background job queue** | ~~8h~~ | **20h** | Celery+Redis config + async task tracking + SSE events + docker-compose + debug cycles for async failures. **This is 2.5 days.** |
| QBR-504 · **JWT auth** | ~~6h~~ | **14h** | Auth system + bcrypt + users table Alembic migration (depends on QBR-501) + middleware + tests |
| QBR-505 · CI/CD pipeline | 5h | **8h** | GitHub Actions YAML + debug cycles + Fly.io secrets config |
| QBR-601 · Insight cards UI | 4h | **6h** | Pure JS/CSS; manageable |
| QBR-602 · Pipeline progress SSE | 6h | **14h** | SSE endpoint + pipeline event hooks + UI progress bar + depends on QBR-503 being stable |
| QBR-603 · Portfolio dashboard | 5h | **10h** | Data aggregation query + sortable/filterable UI |
| QBR-604 · Inline trend charts | 5h | **10h** | Chart.js data pipeline + server SVG/PNG endpoint + chat bubble rendering |
| QBR-605 · Mobile responsive + dark mode | 4h | **6h** | CSS variables refactor + localStorage toggle |
| QBR-701 · Zapier webhook | 3h | **6h** | HMAC signing + retry with backoff + test endpoint |
| QBR-702 · Slack notification | 4h | **8h** | Block Kit message builder + message update on status change + Slack API quirks |
| QBR-703 · GPT Store improvements | 2h | **3h** | Minor; mostly copy changes + one schema update |
| QBR-704 · **Warehouse connectors** | ~~8h~~ | **28h** | Snowflake + BigQuery auth flows + schema detection + type mapping + AES encryption + mocking. **This is the most complex E7 ticket.** |
| QBR-705 · Notion sync | 5h | **10h** | Notion block API complexity + idempotent upsert logic |

---

## Sprint Planning Summary (Revised)

> Sprint capacity assumes **one developer, ~30 focused hours/sprint** (2-week sprint).
> Sprints are loaded to ~80% (24h) to leave buffer for bugs, reviews, and unplanned work.

### Sprint 1 (2 weeks) — Ingestion Hardening
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-101 · Multi-sheet Excel | 5h | High |
| QBR-104 · Ingestion error handling | 5h | High |
| QBR-601 · Insight cards in chat UI | 6h | Medium |
| QBR-404 · Report versioning | 4h | Low |
| **Sprint total** | **20h** | |
| **Buffer (bug/review)** | **4h** | |

### Sprint 2 (2 weeks) — Schema & Memory Foundation
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-103 · Schema v2 unified | 10h | High |
| QBR-301 · Agent session memory | 8h | High |
| **Sprint total** | **18h** | |
| **Buffer** | **6h** | |

### Sprint 3 (2 weeks) — AI Quality + Goals
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-202 · Step 3 prompt improvements | 8h | High |
| QBR-303 · Company goals storage | 6h | Medium |
| QBR-304 · Multi-turn follow-up | 4h | Medium |
| **Sprint total** | **18h** | |
| **Buffer** | **6h** | |

### Sprint 4 (2 weeks) — Report Delivery
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-401 · PDF export | 12h | Medium |
| QBR-403 · Email notification | 6h | Medium |
| QBR-405 · Bulk approve/send | 5h | Medium |
| **Sprint total** | **23h** | |
| **Buffer** | **1h** | |

### Sprint 5 (2 weeks) — Multi-model + Report UI
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-201 · Multi-model routing | 10h | High |
| QBR-402 · Report review UI panel | 12h | Medium |
| **Sprint total** | **22h** | |
| **Buffer** | **2h** | |

### Sprint 6 (2 weeks) — PostgreSQL Migration
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-501 · PostgreSQL migration | 24h | High |
| **Sprint total** | **24h** | |
| **Buffer** | **0h** ⚠️ | This sprint is tight. Split across 3 weeks if needed. |

### Sprint 7 (2 weeks) — Background Workers + Auth
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-503 · Background job queue | 20h | High |
| **Sprint total** | **20h** | |
| **Buffer** | **4h** | |

### Sprint 8 (2 weeks) — Auth + CI/CD + S3
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-504 · JWT auth | 14h | Medium |
| QBR-502 · S3 artifact storage | 8h | High |
| **Sprint total** | **22h** | |
| **Buffer** | **2h** | |

### Sprint 9 (2 weeks) — SSE Progress + Dashboard
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-602 · Pipeline progress SSE | 14h | Medium |
| QBR-605 · Mobile + dark mode | 6h | Low |
| **Sprint total** | **20h** | |
| **Buffer** | **4h** | |

### Sprint 10 (2 weeks) — Integrations
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-701 · Zapier webhook | 6h | Medium |
| QBR-702 · Slack notification | 8h | Medium |
| QBR-603 · Portfolio dashboard | 10h | Medium |
| **Sprint total** | **24h** | |
| **Buffer** | **0h** ⚠️ | |

### Sprint 11–12 (4 weeks) — Remaining
| Ticket | Revised Hours | Priority |
|--------|--------------|----------|
| QBR-102 · PDF table extraction | 10h | Medium |
| QBR-204 · Trend callouts | 10h | Medium |
| QBR-205 · Narrative tone config | 6h | Medium |
| QBR-302 · Past QBR summaries | 8h | Medium |
| QBR-604 · Inline trend charts | 10h | Medium |
| QBR-705 · Notion sync | 10h | Low |
| **Sprint total** | **54h (~2 sprints)** | |

---

## Full Project Estimate — All Phases

| Phase | Tickets | Original Est. | **Realistic Hours** | Status |
|-------|---------|--------------|---------------------|--------|
| **Phase 1 (done)** | **22 tickets** | _not estimated_ | **255h (actual)** | ✅ Complete |
| Phase 2 (Sprint 1–5) | 15 tickets | ~56h | **~101h** | 🔵 In progress |
| Phase 3 (Sprint 6–9) | 7 tickets | ~43h | **~86h** | ⚪ Planned |
| Phase 4 (Sprint 10–12) | 12 tickets | ~47h | **~102h** | ⚪ Planned |
| **Total project** | **56 tickets** | _~249h naive_ | **~544h realistic** | |
| **Remaining work** | **34 tickets** | ~146h | **~289h** | |

### Phase 1 actual hours breakdown (retrospective)

| Sub-Epic | What was built | Actual Hours |
|----------|----------------|-------------|
| QBR-E0A · Core pipeline | 7-step pipeline, models, configs, CLI | **103h** |
| QBR-E0B · Agent & API | LangGraph agent, parsers, stores, FastAPI | **82h** |
| QBR-E0C · UI & integrations | Chat UI, MCP, GPT Store, Streamlit, Docker, docs | **70h** |
| **Phase 1 total** | **57 files · 6,529 lines** | **255h** |

### Phase 2–4 revised hours by category

| Category | Hours | Notes |
|----------|-------|-------|
| AI/LLM improvements | ~57h | Prompt iteration is the biggest variable |
| Agent memory & context | ~26h | Mostly well-scoped once QBR-301 is done |
| Report delivery & workflow | ~40h | PDF export + email + review UI |
| Infrastructure (Postgres, Celery, auth) | ~66h | The heaviest lift — 3 of the 4 largest tickets |
| UI/dashboard | ~46h | SSE, charts, portfolio view, mobile |
| Integrations (Slack, Zapier, Notion, Snowflake) | ~54h | Warehouse connectors dominate |
| **Phase 2–4 total** | **~289h** | ~10 sprints at 30h/sprint |

> **Rule of thumb:** Real-world engineering is roughly **2× the "ideal coding time"** estimate once you account for testing, debugging, integration, and review. Infrastructure work is **3–4×** because distributed systems and database migrations have non-linear failure modes.
>
> **Phase 1 confirmed this** — a naive estimate would have been ~120h. The actual build was ~255h.

---

*This document is the single source of truth for QBR Creator engineering work. Each story branch is named `story/QBR-{number}-{slug}` and maps 1:1 to a ticket above.*
