# QBR Creator – Backend Folder Structure

Canonical layout of the backend (API, agent, parsers, store, pipeline, config). Omitted: `__pycache__/`, virtual env, IDE, and generated output content under `outputs/`, `data_store/chroma/`, `uploads/` (structure only).

```
QBR Creator/
├── app/                          # FastAPI application
│   ├── __init__.py
│   ├── main.py                   # App factory; includes api_router; routes: /, /api, openapi
│   ├── settings.py               # PROJECT_ROOT, UPLOAD_DIR, OUTPUTS_DIR, DATA_STORE_DIR, VECTOR_DB_DIR
│   ├── dependencies.py           # optional_api_key (auth for hosted API)
│   ├── api/                      # API route modules (architecture)
│   │   ├── __init__.py           # api_router (includes upload, query, report)
│   │   ├── upload_routes.py      # POST /upload (uses ingestion_pipeline)
│   │   ├── query_routes.py       # POST /ask, GET /documents, GET /documents/{doc_id}
│   │   └── report_routes.py      # GET /download/deck/{brand_id}/{quarter}
│   └── static/
│       └── index.html            # Chat UI (upload, ask, thinking, steps, download link)
│
├── agent/                        # LangGraph agent (tools + graph)
│   ├── __init__.py
│   ├── graph.py                  # build_agent(), StateGraph, tool bindings (search_docs, get_metrics, run_qbr_report, list_s3, load_s3)
│   ├── run.py                    # run_agent(question, recent_upload), system context builder
│   └── tools.py                  # search_documents, analyze_metrics, generate_chart, generate_qbr_report, list_s3_folder, load_s3_folder
│
├── parsers/                      # Document parsers → ExtractedDocument
│   ├── __init__.py               # parse_document(path) dispatcher
│   ├── schemas.py                # ExtractedDocument (source_path, source_type, quarter, brand_id, brand_name, metrics, slides, raw_text, tables)
│   ├── ingestion_pipeline.py     # run_ingestion(path, doc_id, original_filename): parse → save → vector → copy by brand/quarter
│   ├── csv_parser.py             # CSV → metrics, quarter from period/period_label, brand_id/brand_name
│   ├── excel_parser.py           # Excel (.xlsx/.xls) → same schema
│   ├── ppt_parser.py             # PowerPoint → slides, raw_text
│   ├── pdf_parser.py             # PDF → text, tables
│   └── txt_parser.py             # Plain text → raw_text
│
├── store/                        # Persistence and external data
│   ├── __init__.py
│   ├── structured.py             # documents index (documents.json) + extracted docs (extracted/{id}.json); save_extracted, list_documents, get_extracted, get_metrics_for_brand_quarter
│   ├── vector_store.py           # ChromaDB: add_document, search_documents; skips ChromaDB on Lambda (LAMBDA_TASK_ROOT guard)
│   ├── report_state.py           # Report lifecycle state machine: draft → pending_review → approved → denied → sent
│   ├── report_review.py          # Review store: list_pending_reports, approve/deny/send_report, send log
│   └── s3_client.py              # list_folder(bucket, prefix), download_file(bucket, key, path)
│
├── qbr_agent/                    # Seven-step QBR pipeline
│   ├── __init__.py
│   ├── main.py                   # CLI entry; GenerationConfig, run_pipeline()
│   ├── pipeline.py               # step1_ingest → step2_data_quality → step3_reasoning → step4_trends → step5_narrative → step6_deck → step7_insights_log
│   ├── models.py                 # Brand, MetricDefinition, Period, KPIRecord, Insight, DeckModel, SectionModel, SlideModel, GenerationConfig, etc.
│   ├── ingest.py                 # Step 1: field mapping, normalization, KPI records, DQ issues
│   ├── reasoning_adapter.py      # Step 3: AI metric selection & insights (OpenAI, Anthropic, Bedrock); dev fallback
│   ├── history_service.py        # Step 4: trend computation (QoQ/MoM, spikes/drops)
│   ├── trend_views.py            # Trend views and callouts
│   ├── narrative_prompts.py      # Step 5: narrative drafting
│   ├── deck_assembler.py         # Step 6: PPTX from master template
│   ├── insights_log.py          # Step 7: JSON/CSV insights log
│   └── snapshot_store.py        # Save/load KPI snapshots (optional)
│
├── workers/                      # Worker entry points; SQS-ready for Lambda deployment
│   ├── __init__.py
│   ├── ingestion_worker.py      # run(path) → parsers.ingestion_pipeline.run_ingestion
│   └── report_worker.py         # run(brand_id, quarter) → agent.tools.generate_qbr_report
│
├── config/                       # YAML/JSON configuration
│   ├── field_mapping.yaml        # Raw → canonical field mapping for ingestion
│   ├── ai_config.yaml           # environment (dev/stage/production), reasoning_model (provider, model_id)
│   ├── baseline_kpis.yaml       # Baseline KPIs per segment
│   ├── qbr_outline.yaml         # QBR outline and slide types
│   └── insights_log_schema.json # Schema for insights log
│
├── assets/                       # Static assets for pipeline
│   └── qbr_master_template.potx  # PowerPoint master (required for deck generation)
│
├── data/                         # All runtime + sample data (gitignored except samples/)
│   ├── uploads/                  # Uploaded files (created by app)
│   │   ├── {doc_id}/             # One folder per document, original file
│   │   └── {brand_id}/{quarter}/ # Copies by brand/quarter for pipeline
│   ├── store/                    # Structured store (created by app)
│   │   ├── documents.json        # Index of ingested documents
│   │   ├── extracted/            # {doc_id}.json per document
│   │   └── chroma/               # ChromaDB persistence (vector index)
│   ├── outputs/                  # Pipeline outputs (created by pipeline)
│   │   ├── pptx/                 # Generated .pptx decks
│   │   ├── insights_logs/        # JSON and CSV insights logs
│   │   └── snapshots/            # KPI snapshots per brand/quarter
│   └── samples/                  # Sample input files (committed to repo)
│       └── BRAND123_2024Q4.csv
│
├── dashboard/                    # Streamlit dashboard (optional)
│   └── overview.py              # Template, ingestion, metrics, trends, execution
│
├── aws/                          # AWS cloud infrastructure (SAM / CloudFormation)
│   ├── template.yaml             # SAM template: 4 Lambda functions, SQS queues, S3, EventBridge, IAM
│   ├── samconfig.toml            # SAM deploy defaults (stack: mb-business-review, bucket: mb-business-review)
│   ├── functions/
│   │   ├── MBApiFunction/        # FastAPI → Mangum ASGI adapter (API Gateway trigger)
│   │   ├── MBBrandSummaryIngestFunction/  # Ingestion pipeline (SQS trigger)
│   │   ├── MBQBRReportFunction/  # Full QBR deck generation (SQS trigger)
│   │   └── MBBatchSchedulerFunction/      # Quarterly batch trigger (EventBridge)
│   │       (each: handler.py, requirements.txt, Makefile)
│   └── layers/
│       ├── data-processing/      # pandas, numpy, openpyxl, pdfplumber, python-pptx, pydantic
│       └── ai-libs/              # openai, anthropic, langchain-*, langgraph, mcp
│
├── docs/                         # Documentation
│   ├── system-architecture.md    # Full system architecture diagram
│   ├── architecture-aws-lambda.md  # AWS Lambda production architecture reference
│   ├── architecture-diagrams.md  # Production-grade Mermaid diagrams (C4, sequences)
│   ├── database-schema.md        # Schema for index, extracted, ChromaDB, outputs
│   ├── backend-folder-structure.md  # This file
│   ├── agent-tool-definitions.md # Tool definitions (LangGraph / CrewAI ready)
│   ├── ingestion-flow.md         # Full end-to-end ingestion flow with Mermaid diagram
│   ├── workflow-seven-steps.md   # Seven-step QBR pipeline breakdown
│   ├── core-ai-task-and-layers.md  # Three-layer architecture (Input / AI / Output)
│   ├── rule-based-vs-ai-layer.md # Decision framework: rule-based vs AI
│   ├── dashboard-requirements.md # Streamlit dashboard spec
│   ├── tech-specifications.md    # Stack, env vars, Python 3.13 rationale
│   ├── gpt-store-and-claude-mcp-setup.md  # GPT Store + Claude MCP setup guide
│   └── gpt-store-and-connectors.md        # HTTP connector guide (Zapier, n8n, Make)
│
├── tests/                        # Test suite
│
├── bootstrap.sh                  # Local dev setup (venv, deps, .env, runtime dirs)
├── deploy.sh                     # AWS deployment (sam build + sam deploy)
├── .env                          # API keys, optional AWS/S3 (not committed)
├── requirements.txt
└── README.md
```

---

## Dependency flow (high level)

- **app** → app.api (routers), app.dependencies, app.settings
- **app.api** → app.dependencies, parsers.ingestion_pipeline (upload), agent.run (ask), store.structured (documents), app.settings (report)
- **parsers.ingestion_pipeline** → parsers.parse_document, store.structured, store.vector_store, app.settings
- **agent** → agent.tools, store.structured, store.vector_store, store.s3_client, qbr_agent.pipeline (via tools)
- **workers** → parsers.ingestion_pipeline, agent.tools.generate_qbr_report
- **store** → app.settings (paths); store.vector_store skips ChromaDB on Lambda (LAMBDA_TASK_ROOT guard)
- **qbr_agent** → config/*, assets/*, optional store for snapshot/history
- **aws/functions** → all of the above (copied by SAM Makefile build into each Lambda's artifact)

---

## Lambda 250 MB size analysis

AWS Lambda enforces a **250 MB unzipped limit** on the total deployment package (function code + all referenced layers combined at runtime). This section documents how each function stays within that limit.

### Key exclusions

Two packages from `requirements.txt` must **never** be included in any Lambda deployment artifact:

| Package | Installed size | Reason excluded |
|---|---|---|
| `chromadb` | ~300–500 MB | Local-dev vector store only. `store/vector_store.py` detects `LAMBDA_TASK_ROOT` at import time and skips all ChromaDB calls. |
| `streamlit` | ~100 MB | Local dashboard (`dashboard/overview.py`) only. Never used in any Lambda handler. |

`boto3` / `botocore` are also excluded from all packages — the Python 3.13 Lambda runtime provides them (~90 MB saving per function).

---

### Lambda layers

Dependencies are split into two shared layers so heavy packages are installed once and reused across functions.

#### `MBDataProcessingLayer`  (`aws/layers/data-processing/`)

| Package | Approx. installed size |
|---|---|
| numpy | ~30 MB |
| pandas | ~20 MB |
| openpyxl | ~5 MB |
| pdfplumber + pdfminer.six | ~8 MB |
| python-pptx + lxml | ~8 MB |
| PyYAML | ~1 MB |
| pydantic + pydantic-core | ~8 MB |
| python-dotenv | ~0.5 MB |
| requests + certifi | ~1 MB |
| **Layer total** | **~82 MB** ✓ |

#### `MBAILibsLayer`  (`aws/layers/ai-libs/`)

| Package | Approx. installed size |
|---|---|
| openai | ~3 MB |
| anthropic | ~3 MB |
| langchain-core | ~5 MB |
| langchain-openai | ~1 MB |
| langchain-anthropic | ~1 MB |
| langgraph | ~3 MB |
| httpx + httpcore + anyio | ~7 MB |
| mcp | ~3 MB |
| typing-extensions | ~0.5 MB |
| **Layer total** | **~27 MB** ✓ |

---

### Per-function breakdown

Each function's total = own package (handler + source modules) + referenced layers.

#### `MBBatchSchedulerFunction`

| Component | Size |
|---|---|
| handler.py | < 1 KB |
| Layers | none |
| **Total** | **< 1 MB** ✓ |

No source modules needed — only uses `boto3` (runtime-provided) to send SQS messages.

---

#### `MBApiFunction`

| Component | Size |
|---|---|
| handler.py | < 1 KB |
| Function deps: fastapi, mangum, uvicorn | ~20 MB |
| Source modules: app/, agent/, parsers/, store/, workers/, qbr_agent/, config/ | ~5 MB |
| `MBDataProcessingLayer` | ~82 MB |
| `MBAILibsLayer` | ~27 MB |
| **Total** | **~134 MB** ✓ |

---

#### `MBBrandSummaryIngestFunction`

| Component | Size |
|---|---|
| handler.py | < 1 KB |
| Function deps: python-dotenv, requests | ~1 MB |
| Source modules: workers/, parsers/, store/, config/ | ~3 MB |
| `MBDataProcessingLayer` | ~82 MB |
| **Total** | **~86 MB** ✓ |

Does not need `MBAILibsLayer` — ingestion is a pure data-processing step with no LLM calls.

---

#### `MBQBRReportFunction`

| Component | Size |
|---|---|
| handler.py | < 1 KB |
| Function deps: python-dotenv, requests | ~1 MB |
| Source modules: workers/, qbr_agent/, parsers/, store/, agent/, config/, assets/ | ~8 MB |
| `MBDataProcessingLayer` | ~82 MB |
| `MBAILibsLayer` | ~27 MB |
| **Total** | **~118 MB** ✓ |

This is the heaviest function (runs the full 7-step pipeline including PPTX assembly and LLM reasoning) but remains well under the 250 MB limit because `chromadb`, `streamlit`, `boto3`, and `botocore` are all excluded.

---

### Summary table

| Function | Layers used | Estimated total | Limit |
|---|---|---|---|
| `MBBatchSchedulerFunction` | none | < 1 MB | 250 MB ✓ |
| `MBApiFunction` | data-processing + ai-libs | ~134 MB | 250 MB ✓ |
| `MBBrandSummaryIngestFunction` | data-processing | ~86 MB | 250 MB ✓ |
| `MBQBRReportFunction` | data-processing + ai-libs | ~118 MB | 250 MB ✓ |

All four functions are safely within the 250 MB Lambda deployment limit.
