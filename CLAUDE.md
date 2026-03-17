# CLAUDE.md — AI Agent Context for QBR Creator

This file gives any AI agent (Claude, GPT, Cursor, etc.) the context needed to work
in this repository without reading every file first.

---

## What this project does

**QBR Creator** is a multi-brand Quarterly Business Review automation platform.
It ingests client data (CSV/Excel/PDF/PPTX), runs a seven-step AI pipeline, and
produces branded PowerPoint decks. It is deployed as four AWS Lambda functions behind
an HTTP API, with SQS queues for async jobs and EventBridge for quarterly scheduling.

---

## Root structure (key directories only)

```
QBR Creator/
├── app/              FastAPI application (routes, settings, template resolver)
├── aws/              All AWS cloud infrastructure (SAM template, Lambda functions, layers)
├── config/           YAML config: field_mapping, qbr_outline, ai_config, baseline_kpis
├── dashboard/        Streamlit local dashboard (not deployed to Lambda)
├── data/             ALL runtime + sample data
│   ├── uploads/      Uploaded raw files       ← gitignored
│   ├── store/        Structured store + ChromaDB vector index ← gitignored
│   ├── outputs/      Generated pptx, insights logs, snapshots ← gitignored
│   └── samples/      Sample CSVs committed to repo
├── docs/             Architecture, tech specs, workflow docs
├── parsers/          Document parsers and ingestion pipeline
├── qbr_agent/        Seven-step AI pipeline (the core domain logic)
├── store/            Persistence layer: structured JSON + vector store
├── tests/            Test suite (empty, to be filled)
├── workers/          Ingestion and report background workers
├── agent/            MCP tool wrappers (generate_qbr_report, ingest_document)
├── assets/           PowerPoint master template (.potx)
├── CLAUDE.md         ← you are here
├── STATUS.md         Progress tracker (done / in-progress / not started)
├── bootstrap.sh      Local dev setup script
└── deploy.sh         AWS SAM deploy script
```

---

## Critical path rules

| Rule | Detail |
|---|---|
| **All runtime data lives under `data/`** | `data/uploads/`, `data/store/`, `data/outputs/` — never write to root-level dirs |
| **Paths defined once** | `app/settings.py` owns `UPLOAD_DIR`, `OUTPUTS_DIR`, `DATA_STORE_DIR`. Always import from there. |
| **Lambda env signal** | `os.environ.get("LAMBDA_TASK_ROOT")` is set in Lambda. Guards live in `store/vector_store.py` to skip `chromadb`. |
| **Lambda size limit** | Each Lambda function must stay under 250 MB unzipped. See `docs/backend-folder-structure.md` for the analysis. |
| **`boto3` is runtime-provided** | Never add `boto3`/`botocore` to any `requirements.txt` — they bloat the package by ~90 MB for nothing. |
| **Lambda naming format** | `MB<Purpose>Function` — e.g. `MBApiFunction`, `MBBrandSummaryIngestFunction`. |
| **S3 bucket / CF stack** | Both are `mb-business-review`. Defined in `aws/samconfig.toml`. |

---

## AWS Lambda functions (in `aws/functions/`)

| Function | Trigger | Purpose |
|---|---|---|
| `MBApiFunction` | HTTP API (GET/POST) | FastAPI via Mangum |
| `MBBrandSummaryIngestFunction` | SQS `MBIngestJobsQueue` | Runs ingestion pipeline |
| `MBQBRReportFunction` | SQS `MBReportJobsQueue` | Runs QBR report pipeline |
| `MBBatchSchedulerFunction` | EventBridge cron (quarterly) | Enqueues report jobs for all brands |

---

## Key files to know

| File | Why it matters |
|---|---|
| `app/settings.py` | **All** path constants — change paths here only |
| `qbr_agent/pipeline.py` | Seven-step QBR workflow orchestrator |
| `parsers/ingestion_pipeline.py` | Single entry point for all data ingestion |
| `store/vector_store.py` | ChromaDB wrapper with Lambda guard |
| `store/structured.py` | JSON-based document store |
| `aws/template.yaml` | SAM template — full AWS infrastructure definition |
| `aws/samconfig.toml` | SAM CLI deploy config |
| `config/field_mapping.yaml` | Column alias → canonical metric name |
| `config/qbr_outline.yaml` | Deck section/slide structure |
| `STATUS.md` | What's done, what's next — always check before starting work |

---

## Local dev commands

```bash
# One-time setup
./bootstrap.sh

# Start API server
uvicorn app.main:app --reload --port 8000

# Start dashboard
streamlit run dashboard/overview.py

# Ingest sample data
python -m workers.ingestion_worker --file data/samples/BRAND123_2024Q4.csv

# Deploy to AWS
./deploy.sh
```

---

## What NOT to do

- Do not write files to root-level `uploads/`, `outputs/`, or `data_store/` — those are gone; use `data/` subdirs.
- Do not add `boto3`/`botocore`/`chromadb`/`streamlit` to any Lambda `requirements.txt`.
- Do not edit `aws/template.yaml` Lambda names — they must match the `MB———-Function` convention.
- Do not create new top-level source folders without updating `docs/backend-folder-structure.md`.
- Do not commit `.env` — use `.env.example` to document new variables.
