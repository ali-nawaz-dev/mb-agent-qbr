# QBR Creator — Project Status

> Living document. Update this file whenever a meaningful piece of work lands or a decision is made.
> Last updated: 2026-03-17

---

## What this project is

An AI-powered Business Analyst Agent that turns quarterly brand data (CSV / Excel / PDF / PPT / TXT) into fully formatted QBR PowerPoint decks. It exposes a chat UI, a REST API, a Claude MCP server, and a GPT Store Custom Action. The core is a deterministic 7-step pipeline (ingest → quality → AI insights → trends → narrative → deck → log) orchestrated by a LangGraph agent.

---

## Current architecture at a glance

```
Browser / GPT / Claude Desktop
        │
        ▼
FastAPI (app/)  ──►  LangGraph Agent (agent/)
        │                     │
        ▼                     ▼
Parsers (parsers/)     agent/tools.py
        │              ├── search_documents   → store/vector_store.py (ChromaDB)
        ▼              ├── get_metrics        → store/structured.py
store/structured.py    ├── run_qbr_report     → qbr_agent/pipeline.py
store/vector_store.py  ├── list_s3 / load_s3  → store/s3_client.py
                       └── chart_summary

qbr_agent/pipeline.py  (7-step pipeline)
├── Step 1  ingest.py          — field mapping, KPI normalisation
├── Step 2  pipeline.py        — data quality checks
├── Step 3  reasoning_adapter  — AI: metric selection + insights (OpenAI / Anthropic / Bedrock)
├── Step 4  history_service    — QoQ / MoM trend computation
├── Step 5  narrative_prompts  — executive narrative drafting
├── Step 6  deck_assembler     — python-pptx PPTX from master template
└── Step 7  insights_log       — JSON + CSV audit log
```

**Runtime storage (local / dev):** file-based JSON (`data_store/`, `outputs/`), ChromaDB (`data_store/chroma/`).  
**Cloud storage (Lambda):** S3 bucket `mb-business-review` — infrastructure code written, not yet deployed.

---

## Done ✅

### Core pipeline
- [x] 7-step QBR pipeline (`qbr_agent/`) — ingest, DQ, AI reasoning, trends, narrative, PPTX, insights log
- [x] Multi-format parsers — CSV, Excel (multi-sheet auto-detect), PDF (table extraction), PPT (slide text), TXT
- [x] Field mapping config (`config/field_mapping.yaml`) — raw column aliases → canonical KPIRecord schema
- [x] KPI snapshot store — per-brand/quarter JSON snapshots for QoQ trend context
- [x] AI reasoning adapter — OpenAI, Anthropic, AWS Bedrock (Converse API), dev fallback (no LLM cost)

### API + agent
- [x] FastAPI app (`app/`) — upload, ask, documents, download deck, report review endpoints
- [x] LangGraph agent (`agent/`) — 7 tools: search_docs, get_metrics, chart_summary, run_qbr_report, list_s3, load_s3
- [x] Chat UI (`app/static/index.html`) — drag-and-drop upload, message bubbles, thinking steps, insight cards, download link
- [x] Report review workflow — state machine: draft → pending_review → approved → denied → sent; approve/deny/send/bulk endpoints
- [x] Optional API key auth (`QBR_API_KEY`) — Bearer token + X-API-Key header

### Integrations
- [x] Claude MCP — stdio transport (`mcp_server.py`) for Claude Desktop, SSE transport (`/mcp/sse`) for claude.ai remote
- [x] GPT Store Custom Actions — OpenAPI schema with `QBR_PUBLIC_URL` injection, `/upload/text` + `/upload/base64` for GPT-friendly uploads

### Infrastructure
- [x] Docker (`Dockerfile`) — `python:3.13-slim`, non-root, health check, `EXPOSE 8080`
- [x] `bootstrap.sh` — local dev setup (Python 3.13 check, venv, deps, .env copy, runtime dirs)
- [x] `deploy.sh` — SAM build + deploy with bucket/stack defaults, credential checks, stack output printer
- [x] AWS SAM template (`aws/template.yaml`) — 4 Lambda functions, 2 SQS queues + DLQs, S3 bucket, EventBridge, IAM
- [x] Lambda layers — `MBDataProcessingLayer` (~82 MB), `MBAILibsLayer` (~27 MB) — all functions within 250 MB limit
- [x] `store/vector_store.py` Lambda guard — detects `LAMBDA_TASK_ROOT` and skips ChromaDB import (prevents 300–500 MB inclusion)

### Documentation
- [x] 14 docs in `docs/` — architecture, Lambda, diagrams, ingestion flow, tool definitions, MCP setup, tech specs, etc.
- [x] `docs/backend-folder-structure.md` — full directory map + 250 MB Lambda size analysis

### Housekeeping
- [x] Dead code removed — `agents/`, `models/`, `services/`, `tools/` facade folders, `store/vector_db.py`, `test.pptx`
- [x] 2 deprecated docs removed — `qbr-ai-agent-rebuild.md`, `qbr-ai-agent-restructure-review.md`

---

## In progress 🔄

| Item | Status | Location |
|---|---|---|
| First AWS Lambda deployment | Infrastructure code written; **not yet deployed** | `aws/` |

---

## Not started ❌

Listed in priority order.

### Phase 2 — Agent quality + report delivery

| Item | Why it matters | Key files to touch |
|---|---|---|
| Agent session memory (LangGraph checkpointer) | Agent forgets context between messages | `agent/graph.py`, `agent/run.py`, `app/api/query_routes.py` |
| Past QBR summaries as agent context | Agent can reference last quarter's insights automatically | `agent/tools.py`, `store/structured.py`, `qbr_agent/pipeline.py` |
| PDF export (`GET /download/pdf/{brand_id}/{quarter}`) | Clients can't always open PPTX | `app/api/report_routes.py`, new `services/pdf_export.py` |
| Report review panel in chat UI | Approve/deny/send from within the chat | `app/static/index.html` |
| Step 3 prompt improvements — action items + confidence | Richer AI output | `qbr_agent/reasoning_adapter.py` |
| Email notification on report ready | Reviewer gets notified without polling | new `services/email_service.py` |

### Phase 3 — Infrastructure scale

| Item | Why it matters | Key files to touch |
|---|---|---|
| First Lambda deploy + smoke test | Validate the `aws/` SAM infrastructure end-to-end | `aws/`, `deploy.sh` |
| PostgreSQL for structured store | Replace file-based JSON store; needed for multi-user / concurrency | new `store/db.py`, `store/structured.py` |
| S3 artifact storage for decks + logs | Replace `outputs/` local writes; required for Lambda (no persistent disk) | `qbr_agent/pipeline.py`, `store/s3_client.py`, `app/api/report_routes.py` |
| Background job queue (SQS → Lambda) | Pipeline is currently synchronous in-process; Lambda SQS workers are ready but app isn't wired to them yet | `workers/`, `app/api/report_routes.py` |
| JWT authentication | Replace single `QBR_API_KEY` with per-user tokens | `app/dependencies.py`, new `app/api/auth_routes.py` |
| CI/CD — GitHub Actions → Docker → deploy | Automated lint → test → build → deploy pipeline | new `.github/workflows/` |
| Real-time pipeline progress (SSE) | User sees step-by-step progress, not a spinner | new `app/api/job_routes.py`, `app/static/index.html` |

### Phase 4 — Integrations

| Item | Notes |
|---|---|
| Slack notification on report ready | Block Kit message with Approve + Download buttons |
| Zapier / n8n webhook on pipeline completion | WEBHOOK_URL env var; HMAC-SHA256 signed payload |
| Snowflake / BigQuery connector | Pull fresh brand data without manual CSV upload |
| Notion insights sync | Auto-create Notion page per brand/quarter after report generation |
| Multi-brand portfolio dashboard | All brands, latest QBR status, key metrics at a glance |

---

## Key decisions made

| Decision | Rationale |
|---|---|
| Python 3.13 | Current stable, security support until 2029, PEP 695 type aliases, GIL opt-out |
| LangGraph over CrewAI | Explicit state machine; easier to reason about tool selection and add memory later |
| File-based store (local) | Fast to iterate for Phase 1; PostgreSQL migration is Phase 3 |
| ChromaDB local only | 300–500 MB installed — never bundled in Lambda; `LAMBDA_TASK_ROOT` guard in `store/vector_store.py` |
| Two SQS queues (ingest + report) | Clean separation; ingest is fast (300s timeout), report is slow (600s timeout) |
| Lambda naming `MB{Name}Function` | Consistent prefix; e.g. `MBBrandSummaryIngestFunction`, `MBQBRReportFunction` |
| S3 bucket + CF stack both `mb-business-review` | Single bucket, path-prefix-organised; one stack name is easy to track |
| SAM Makefile build per function | Monorepo — each Lambda copies only the source modules it needs; keeps packages lean |
| `streamlit` excluded from Lambda | Dashboard is local-only; never needed in production compute |
| `boto3` excluded from Lambda packages | Python 3.13 Lambda runtime provides it (~90 MB saving per function) |

---

## How to run

```bash
# Local dev (first time)
./bootstrap.sh
source .venv/bin/activate
uvicorn app.main:app --reload --port 8080

# Streamlit dashboard
streamlit run dashboard/overview.py

# Ingestion CLI
python -m workers.ingestion_worker --file data/samples/BRAND123_2024Q4.csv

# Deploy to AWS
./deploy.sh                # production (mb-business-review stack)
./deploy.sh --stage dev    # dev stack (mb-business-review-dev)
./deploy.sh --guided       # first-time interactive setup
```

---

## Important files for agents

| File | What to know |
|---|---|
| `app/main.py` | FastAPI app factory; all routers included here |
| `agent/tools.py` | All 7 LangGraph tools — start here to understand agent capabilities |
| `agent/graph.py` | StateGraph definition — tool bindings, conditional routing |
| `qbr_agent/pipeline.py` | 7-step pipeline orchestrator — core logic |
| `qbr_agent/reasoning_adapter.py` | LLM abstraction — OpenAI / Anthropic / Bedrock |
| `parsers/ingestion_pipeline.py` | Full ingestion flow: parse → store → vector → snapshot |
| `store/vector_store.py` | ChromaDB wrapper; has `_IS_LAMBDA` guard — do not remove |
| `store/report_state.py` | Report lifecycle state machine |
| `aws/template.yaml` | SAM template — source of truth for all Lambda/SQS/S3/EventBridge config |
| `aws/functions/*/Makefile` | SAM build targets — controls what source gets copied into each Lambda |
| `config/field_mapping.yaml` | Column alias → canonical name — edit this to support new data formats |
| `config/ai_config.yaml` | LLM provider config per environment |
| `.env.example` | All required env vars with descriptions |

---

## Naming conventions

| Thing | Convention | Example |
|---|---|---|
| Lambda functions | `MB{Descriptor}Function` | `MBBrandSummaryIngestFunction` |
| S3 bucket | `mb-business-review` | single bucket, prefix-organised |
| CloudFormation stack | `mb-business-review` | prod; `mb-business-review-dev` for dev |
| SQS queues | `mb-business-review-{type}-jobs` | `mb-business-review-ingest-jobs` |
| S3 prefixes | `decks/`, `insights/`, `snapshots/`, `templates/`, `uploads/` | `decks/BRAND123/2024Q4/` |
