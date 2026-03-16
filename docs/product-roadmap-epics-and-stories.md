# QBR Creator — Product Requirements, Epics & Jira Stories
> **Living Document** · Last updated: 2026-03-17 · Owner: Sheikh Ali
> Notion source: https://www.notion.so/QBR-Creator-Product-Requirements-Phased-Roadmap-31f4523551a5800784b2e2e53afc7e34

---

## Product Vision

**QBR Creator** is an AI-powered Business Analyst Agent that transforms quarterly brand data into fully formatted, client-ready Quarterly Business Review PowerPoint decks. It combines a deterministic 7-step pipeline (ingest → quality → insights → trends → narrative → deck → log) with a conversational LangGraph agent, enabling account managers to ask natural-language questions, generate reports, and deliver them to clients — all from a single chat interface.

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

# EPIC QBR-E1 — Data Ingestion & Parsing

> **Goal:** Make the ingestion pipeline robust across all supported file formats with unified schema, validation feedback, and batch upload support.
> **Phase:** 2 | **Priority:** High | **Labels:** `ingestion` `backend`

---

### QBR-101 · Multi-sheet Excel ingestion with auto-sheet detection
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 2 | **Est. Hours:** 3h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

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
**Type:** Story | **Points:** 2 | **Est. Hours:** 2h | **Phase:** 2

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
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 2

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
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 2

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 6h | **Phase:** 2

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 3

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
**Type:** Story | **Points:** 8 | **Est. Hours:** 8h | **Phase:** 3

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 3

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
**Type:** Story | **Points:** 8 | **Est. Hours:** 8h | **Phase:** 3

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
**Type:** Story | **Points:** 6 | **Est. Hours:** 6h | **Phase:** 3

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 3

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
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 2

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
**Type:** Story | **Points:** 6 | **Est. Hours:** 6h | **Phase:** 3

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 3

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 3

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
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 3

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
**Type:** Story | **Points:** 3 | **Est. Hours:** 3h | **Phase:** 4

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
**Type:** Story | **Points:** 4 | **Est. Hours:** 4h | **Phase:** 4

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
**Type:** Story | **Points:** 2 | **Est. Hours:** 2h | **Phase:** 4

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
**Type:** Story | **Points:** 8 | **Est. Hours:** 8h | **Phase:** 4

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
**Type:** Story | **Points:** 5 | **Est. Hours:** 5h | **Phase:** 4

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

## Sprint Planning Summary

### Sprint 1 (2 weeks) — Agent Memory + Ingestion Hardening
| Ticket | Est. Hours | Priority |
|--------|-----------|----------|
| QBR-101 · Multi-sheet Excel | 3h | High |
| QBR-103 · Schema v2 unified | 4h | High |
| QBR-104 · Ingestion error handling | 3h | High |
| QBR-301 · Agent session memory | 5h | High |
| QBR-601 · Insight cards in chat UI | 4h | Medium |
| **Sprint total** | **19h** | |

### Sprint 2 (2 weeks) — AI Quality + Report Delivery
| Ticket | Est. Hours | Priority |
|--------|-----------|----------|
| QBR-201 · Multi-model routing | 3h | High |
| QBR-202 · Step 3 prompt improvements | 3h | High |
| QBR-302 · Past QBR summaries | 4h | High |
| QBR-401 · PDF export | 6h | Medium |
| QBR-402 · Review UI panel | 5h | Medium |
| **Sprint total** | **21h** | |

### Sprint 3 (2 weeks) — Memory + Workflow completion
| Ticket | Est. Hours | Priority |
|--------|-----------|----------|
| QBR-303 · Company goals storage | 4h | Medium |
| QBR-304 · Multi-turn follow-up | 3h | Medium |
| QBR-403 · Email notification | 4h | Medium |
| QBR-404 · Report versioning | 3h | Low |
| QBR-203 · DQ AI messages | 2h | Low |
| **Sprint total** | **16h** | |

### Sprint 4–6 — Infrastructure Scale (Phase 3)
| Ticket | Est. Hours | Priority |
|--------|-----------|----------|
| QBR-501 · PostgreSQL migration | 8h | High |
| QBR-503 · Background job queue | 8h | High |
| QBR-502 · S3 artifact storage | 5h | High |
| QBR-504 · JWT auth | 6h | Medium |
| QBR-505 · CI/CD pipeline | 5h | Medium |
| QBR-602 · Pipeline progress SSE | 6h | Medium |
| QBR-603 · Portfolio dashboard | 5h | Medium |
| **Sprint total** | **43h** | |

### Sprint 7–9 — Integrations (Phase 4)
| Ticket | Est. Hours | Priority |
|--------|-----------|----------|
| QBR-701 · Zapier webhook | 3h | Medium |
| QBR-702 · Slack notification | 4h | Medium |
| QBR-604 · Inline trend charts | 5h | Medium |
| QBR-704 · Warehouse connectors | 8h | Low |
| QBR-705 · Notion sync | 5h | Low |
| **Sprint total** | **25h** | |

---

## Total Estimate

| Phase | Tickets | Hours |
|-------|---------|-------|
| Phase 1 (done) | — | ✅ |
| Phase 2 (Sprint 1–3) | 15 tickets | ~56h |
| Phase 3 (Sprint 4–6) | 7 tickets | ~43h |
| Phase 4 (Sprint 7–9) | 5+ tickets | ~25h |
| **Total remaining** | **27 tickets** | **~124h** |

---

*This document is the single source of truth for QBR Creator engineering work. Each story branch is named `story/QBR-{number}-{slug}` and maps 1:1 to a ticket above.*
