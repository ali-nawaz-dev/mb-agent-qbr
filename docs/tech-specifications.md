# QBR Creator — Technical Specifications

> Single source of truth for runtime versions, dependency policy, and infrastructure requirements.

---

## Python Version

| Setting | Value |
|---|---|
| **Required version** | **Python 3.13** |
| Minimum | `>=3.13` (enforced in `pyproject.toml`) |
| Canonical pin | `.python-version` → `3.13` |
| Docker base image | `python:3.13-slim` |
| CI/CD | `actions/setup-python@v5` with `python-version: "3.13"` |
| Dev venv | `.venv/` created with Python 3.13 |

### Why 3.13?

- **Type system improvements**: `PEP 695` type aliases (`type X = Y`) and improved `TypeVar` syntax reduce boilerplate in Pydantic models.
- **GIL opt-out (PEP 703)**: free-threaded builds available — relevant for future parallel pipeline steps.
- **`tomllib` built-in**: `pyproject.toml` can be read without a third-party library.
- **Performance**: 3.13 is ~5–10% faster than 3.11 in CPython benchmarks.
- **LTS alignment**: 3.13 is the current stable release as of March 2026; security support until October 2029.

### Enforcement

```toml
# pyproject.toml
[project]
requires-python = ">=3.13"
```

```
# .python-version  (read by pyenv, mise, asdf)
3.13
```

```dockerfile
# Dockerfile
FROM python:3.13-slim
```

---

## Core Framework Stack

| Layer | Library | Version | Purpose |
|---|---|---|---|
| **Web framework** | FastAPI | `>=0.115` | API server, OpenAPI schema, streaming |
| **ASGI server** | Uvicorn | `>=0.32` | Production HTTP server |
| **AI agent** | LangGraph | `>=0.2` | Stateful multi-step agent graph |
| **LLM clients** | LangChain Core / OpenAI / Anthropic | `>=0.3 / >=0.2 / >=0.2` | LLM abstraction layer |
| **Data models** | Pydantic | `>=2.5` | Schema validation, serialisation |
| **Config** | PyYAML | `>=6.0` | `field_mapping.yaml`, `ai_config.yaml` |
| **Env vars** | python-dotenv | `>=1.0` | `.env` loader |

---

## AI / ML Stack

| Layer | Library | Version | Purpose |
|---|---|---|---|
| **OpenAI** | openai | `>=1.12` | GPT-4o-mini for Steps 3 + 5 |
| **Anthropic** | anthropic | `>=0.18` | Claude 3.5 Sonnet (alt provider) |
| **AWS Bedrock** | boto3 | `>=1.34` | Third provider via Converse API |
| **Vector store** | chromadb | `>=0.5` | Semantic search over ingested docs |
| **MCP** | mcp | `>=1.0` | Claude Desktop (stdio) + remote SSE |

---

## Data Processing Stack

| Layer | Library | Version | Purpose |
|---|---|---|---|
| **DataFrames** | pandas | `>=2.2` | CSV / Excel parsing and field mapping |
| **Numerics** | numpy | `>=1.26` | Aggregation and trend calculations |
| **Excel** | openpyxl | `>=3.1` | `.xlsx` read / write |
| **PDF** | pdfplumber | `>=0.11` | Table and text extraction from PDFs |
| **PowerPoint** | python-pptx | `>=0.6.23` | PPTX assembly (Step 6) |

---

## Infrastructure & Cloud

| Component | Technology | Notes |
|---|---|---|
| **Container** | Docker (`python:3.13-slim`) | Multi-stage; non-root user |
| **Object storage** | AWS S3 | Brand data source; template storage |
| **Compute** | Fly.io / Railway / Render | Stateless ASGI container |
| **CI/CD** | GitHub Actions | Lint → Test → Docker build → Deploy |
| **Secret management** | Environment variables | Injected at runtime; never in image |

---

## Environment Variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `OPENAI_API_KEY` | ✅ (or Anthropic/Bedrock) | — | LLM provider key |
| `ANTHROPIC_API_KEY` | optional | — | Anthropic Claude key |
| `AWS_ACCESS_KEY_ID` | ✅ for S3/Bedrock | — | AWS credentials |
| `AWS_SECRET_ACCESS_KEY` | ✅ for S3/Bedrock | — | AWS credentials |
| `AWS_REGION` | optional | `us-east-1` | AWS region |
| `S3_BUCKET` | ✅ for S3 ingest | — | Bucket holding brand data files |
| `S3_PREFIX` | optional | `reports/` | Key prefix within the bucket |
| `QBR_AGENT_MODEL` | optional | `openai` | `openai` \| `anthropic` \| `bedrock` |
| `QBR_API_KEY` | recommended | — | Bearer token for API auth |
| `QBR_PUBLIC_URL` | ✅ for GPT/MCP | — | Public HTTPS URL (e.g. Fly.io domain) |
| `TEMPLATE_S3_BUCKET` | optional | — | S3 bucket for `.potx` master template |
| `TEMPLATE_S3_KEY` | optional | — | S3 key for `.potx` master template |

---

## Directory Structure

```
qbr-creator/
├── app/                    FastAPI application
│   ├── api/                Route handlers (upload, report, query, brand, MCP)
│   ├── static/             Chat UI (index.html — single file, no framework)
│   ├── main.py             App factory, router composition, OpenAPI schema
│   ├── settings.py         Path constants (UPLOAD_DIR, DATA_STORE_DIR, OUTPUTS_DIR)
│   └── template_resolver.py  Master template resolution (local or S3)
│
├── agent/                  LangGraph agent
│   ├── graph.py            StateGraph, ToolNode, conditional routing
│   ├── tools.py            7 tools: search_docs, get_metrics, run_qbr_report …
│   └── run.py              run_agent() / run_agent_with_steps()
│
├── parsers/                Document parsers
│   ├── __init__.py         parse_document() dispatcher
│   ├── schemas.py          ExtractedDocument schema
│   ├── normalizer.py       ExtractedDocument → KPIRecord[] (field_mapping.yaml)
│   ├── ingestion_pipeline.py  Full orchestrator → IngestionResult
│   ├── csv_parser.py
│   ├── excel_parser.py     Multi-sheet auto-detect
│   ├── pdf_parser.py
│   ├── ppt_parser.py
│   └── txt_parser.py
│
├── qbr_agent/              7-step pipeline
│   ├── pipeline.py         run_pipeline() orchestrator (Steps 1–7)
│   ├── ingest.py           Legacy CSV normalizer (kept for compat)
│   ├── reasoning_adapter.py  LLM abstraction (OpenAI / Anthropic / Bedrock)
│   ├── snapshot_store.py   KPI snapshot persistence
│   ├── history_service.py  QoQ / MoM trend computation
│   ├── trend_views.py      Trend view builder
│   ├── narrative_prompts.py  Step 5 prompt construction
│   ├── deck_assembler.py   python-pptx PPTX assembly
│   ├── insights_log.py     JSON + CSV log writer
│   └── models.py           Domain models (KPIRecord, Brand, Insight …)
│
├── store/                  Persistence layer
│   ├── s3_client.py        S3 list + download (raises on failure)
│   ├── structured.py       documents.json index + extracted/ JSON store
│   ├── vector_store.py     ChromaDB wrapper
│   ├── report_state.py     Report lifecycle state machine
│   └── report_review.py    Review workflow (approve / deny / send)
│
├── workers/
│   └── ingestion_worker.py  Queue-ready worker; CLI for S3 batch ingest
│
├── config/
│   ├── ai_config.yaml      LLM provider config (environment, model_id)
│   ├── field_mapping.yaml  Column alias → canonical name mapping
│   ├── qbr_outline.yaml    Deck section / slide structure
│   └── baseline_kpis.yaml  KPI priority and display config
│
├── data/                   Runtime + sample data
│   ├── uploads/            Uploaded raw files (gitignored)
│   ├── outputs/            Generated artifacts (gitignored)
│   │   ├── pptx/           QBR decks: {brand_id}_{quarter}_QBR.pptx
│   │   ├── insights_logs/  JSON + CSV insight logs
│   │   └── snapshots/      KPI snapshots: {brand_id}/{quarter}.json
│   ├── store/              Structured store + vector index (gitignored)
│   │   ├── documents.json  Ingested document index
│   │   ├── extracted/      Per-document extracted data JSON
│   │   └── chroma/         ChromaDB vector store
│   └── samples/            Sample input files (committed)
│
├── pyproject.toml          ← Python 3.13 declared here (requires-python = ">=3.13")
├── .python-version         ← 3.13 (read by pyenv / mise / asdf)
├── requirements.txt        Flat dependency list for pip
├── Dockerfile              FROM python:3.13-slim
└── .env.example            All required env vars documented
```

---

## Dev Setup

```bash
# 1. Ensure Python 3.13 is active
python --version          # Python 3.13.x
# or: pyenv install 3.13 && pyenv local 3.13

# 2. Create venv and install
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"   # installs project + dev deps from pyproject.toml

# 3. Configure environment
cp .env.example .env
# Edit .env — set OPENAI_API_KEY, S3_BUCKET, QBR_API_KEY at minimum

# 4. Run the server
uvicorn app.main:app --reload --port 8080

# 5. Run tests
pytest

# 6. Lint
ruff check .
```

---

## Ingestion Quick Reference

```bash
# Ingest from S3 (uses S3_BUCKET + S3_PREFIX from .env)
curl -X POST http://localhost:8080/ingest/s3 \
     -H "Authorization: Bearer $QBR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{}'

# Ingest a specific S3 prefix
curl -X POST http://localhost:8080/ingest/s3 \
     -H "Authorization: Bearer $QBR_API_KEY" \
     -d '{"bucket": "my-qbr-data", "prefix": "reports/2024Q4/"}'

# CLI batch ingest
python -m workers.ingestion_worker \
       --s3-bucket my-qbr-data \
       --s3-prefix reports/2024Q4/ \
       --json
```

---

*Last updated: 2026-03-17*
