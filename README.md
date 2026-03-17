# QBR Creator

**QBR Creator** generates Quarterly Business Review (QBR) PowerPoint decks from quarterly data. You use it via the **chat-style AI agent** (upload data, ask in natural language, get reports) or via the **CLI**. The agent runs a fixed **seven-step pipeline** (ingest → quality → insights → trends → narrative → deck → insights log) under the hood.

---

## Quick start

1. **Clone the repo, then run bootstrap:**

```bash
./bootstrap.sh
```

Bootstrap verifies Python 3.13+, creates a `.venv`, installs all dependencies, copies `.env.example` → `.env`, and creates all runtime directories under `data/`.

2. **Add your API keys** to `.env`:

```bash
OPENAI_API_KEY=sk-...          # recommended
# ANTHROPIC_API_KEY=...        # optional, for Claude
```

3. **Add the PowerPoint master** (required for deck generation):

```text
assets/qbr_master_template.potx
```

4. **Start the API:**

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

5. **Open the chat UI:** [http://localhost:8000](http://localhost:8000)

   - **Upload** a CSV or Excel file (e.g. `data/samples/BRAND123_2024Q4.csv`).
   - Ask: *"Generate a QBR report for BRAND123 for 2024Q4"* (or *"generate a report from this file"*).
   - Download the generated deck from the link in the reply.

**API keys (optional for chat):** With no key, upload and document list still work; the agent needs a key to reply. See [Configuration](#configuration) below.

---

## QBR AI Agent (main interface)

The primary way to use QBR Creator is the **web UI** and **REST API**.

| What | How |
|------|-----|
| **Chat UI** | `GET /` – upload files, ask questions, get reports, download decks. |
| **Upload** | `POST /upload` – CSV, Excel (.xlsx/.xls), PPT, PDF, TXT. Files are parsed and indexed for search and QBR. |
| **Ask** | `POST /ask` – natural-language question; agent uses tools and returns an answer. |
| **Documents** | `GET /documents` – list ingested documents (doc_id, filename, brand_id, quarter). |
| **Download deck** | `GET /download/deck/{brand_id}/{quarter}` – download the latest generated QBR PowerPoint. |
| **API info** | `GET /api` – endpoint list. |

### What the agent can do

- **Search** uploaded documents by meaning.
- **List and analyze metrics** for a brand/quarter (or list available brand/quarters).
- **Generate a QBR report** – runs the seven-step pipeline and returns a download link for the `.pptx`.
- **Use S3** – list and load CSV/Excel from an S3 bucket/folder, then search or generate reports (e.g. *"Load S3 bucket my-bucket prefix reports/2024Q4"* then *"Generate QBR for BRAND123 2024Q4"*).  
  AWS: set `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` in `.env` or use IAM.

The agent uses **LangGraph** and tools: `search_docs`, `get_metrics`, `chart_summary`, `run_qbr_report`, `list_s3`, `load_s3`. Parsed data is stored in `data/store/` and indexed in **ChromaDB** for semantic search.

---

## How it works

- **Pipeline** (`qbr_agent/`): ingest → data quality → metric selection & insights (AI) → trend analysis → narrative → PPTX assembly → insights log. See `docs/workflow-seven-steps.md`.
- **Agent** (`app/`, `agent/`, `parsers/`, `store/`): FastAPI app, document parsers, structured + vector store, LangGraph agent. The **generate QBR report** tool invokes the pipeline.
- **Config** (`config/`): `field_mapping.yaml`, `ai_config.yaml`, `qbr_outline.yaml`, etc.

### Project layout

| Path | Purpose |
|------|---------|
| `app/` | FastAPI app, static chat UI, upload/ask/download routes. |
| `agent/` | MCP tool wrappers (generate_qbr_report, ingest_document). |
| `parsers/` | CSV, Excel, PPT, PDF, TXT → normalized extracted docs. |
| `store/` | Structured JSON index, ChromaDB vector store, S3 client. |
| `qbr_agent/` | Seven-step pipeline (ingest, reasoning_adapter, deck_assembler, etc.). |
| `workers/` | Ingestion and report background workers (also used by Lambda). |
| `config/` | field_mapping, ai_config, qbr_outline, baseline_kpis. |
| `assets/` | `qbr_master_template.potx` (required for decks). |
| `dashboard/` | Streamlit overview (template, metrics, trends, execution). |
| `aws/` | SAM template, Lambda functions, and layers for cloud deployment. |
| `data/` | All runtime data and samples (see below). |
| `docs/` | Architecture, tech specs, workflow and API documentation. |
| `tests/` | Test suite. |

### `data/` directory

```
data/
├── uploads/        Uploaded raw files (gitignored)
├── store/          Structured JSON index + ChromaDB vector store (gitignored)
├── outputs/        Generated pptx, insights logs, snapshots (gitignored)
└── samples/        Sample input files committed to repo
```

---

## Configuration

### API keys and .env

- **Chat agent:** Needs an LLM key to answer and run reports. Set **`OPENAI_API_KEY`** (recommended; uses gpt-4o-mini) or **`ANTHROPIC_API_KEY`** in `.env`. Keys are loaded from the environment (and from `.env` when the app loads it).
- **Pipeline (Step 3):** Uses `config/ai_config.yaml` (environment: dev/stage/production). In **dev** with **no** API key set, the pipeline uses a **template fallback** (no LLM, no cost). For real insights, set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, or use Bedrock (IAM).
- **Optional:** `QBR_AGENT_MODEL=anthropic` to force Claude for chat; default is OpenAI gpt-4o-mini.  
  **Cost:** See [Reducing AI cost](#reducing-ai-cost) below.
- **GPT Store / connectors:** When hosting the API for Custom GPT Actions or Zapier/n8n, set `QBR_PUBLIC_URL` (e.g. `https://your-app.fly.dev`) and optionally `QBR_API_KEY` for auth. See `docs/gpt-store-and-claude-mcp-setup.md`.

### Reducing AI cost

- **Chat:** Uses **gpt-4o-mini** by default. Set `QBR_AGENT_MODEL=anthropic` only if you want Claude. Agent uses a short system prompt, capped tool output, and `max_tokens=1024`.
- **Pipeline:** Keep `environment: dev` and `model_id: gpt-4o-mini` in `config/ai_config.yaml`. Optional: `QBR_REASONING_MAX_TOKENS=1500` to cap output tokens.
- **No key in dev:** Pipeline runs with template fallback (no LLM); no cost.

### Assets

- Put the MB‑approved PowerPoint master at **`assets/qbr_master_template.potx`**. It defines layouts, fonts, colors, and chart styles for generated decks.

---

## Data inputs

For each report you need quarterly data (e.g. CSV/Excel) with brand identifier, period (e.g. month/quarter), and metric values. The pipeline normalizes this via `config/field_mapping.yaml`. Sample: `data/samples/BRAND123_2024Q4.csv`. You can upload via the UI, use S3 (agent tools), or point the CLI at a file.

---

## Other ways to run

### CLI (pipeline only)

```bash
python -m qbr_agent.main \
  --brand-id BRAND123 \
  --quarter 2024Q4 \
  --input data/samples/BRAND123_2024Q4.csv \
  --output-dir data/outputs \
  --snapshot-dir data/outputs/snapshots \
  --history-horizon 4
```

Runs the seven-step pipeline and writes `data/outputs/pptx/`, insights logs, and snapshots.

### Ingest a file directly

```bash
python -m workers.ingestion_worker --file data/samples/BRAND123_2024Q4.csv
```

### Dashboard (Streamlit)

```bash
streamlit run dashboard/overview.py
```

Overview of template, ingestion, metrics, trend views, and execution. See `docs/dashboard-requirements.md`.

---

## AWS deployment

The project deploys to AWS Lambda via SAM. All cloud infrastructure lives in `aws/`.

```bash
./deploy.sh
```

Deploy script checks for AWS CLI / SAM CLI, creates the `mb-business-review` S3 artifact bucket if needed, collects API keys, runs `sam build`, and deploys the `mb-business-review` CloudFormation stack.

| Lambda function | Trigger | Purpose |
|---|---|---|
| `MBApiFunction` | HTTP API | FastAPI app via Mangum |
| `MBBrandSummaryIngestFunction` | SQS | Runs ingestion pipeline |
| `MBQBRReportFunction` | SQS | Runs report pipeline |
| `MBBatchSchedulerFunction` | EventBridge (quarterly) | Enqueues batch report jobs |

See `aws/template.yaml` for the full infrastructure definition and `docs/architecture-aws-lambda.md` for the architecture overview.

---

## Docs and references

| Doc | What's in it |
|---|---|
| `STATUS.md` | What's done, in progress, and not yet started |
| `CLAUDE.md` | AI agent context — read this before making changes |
| `docs/system-architecture.md` | Full system diagram and data flow |
| `docs/backend-folder-structure.md` | Directory layout, roles, and Lambda size analysis |
| `docs/workflow-seven-steps.md` | The seven-step pipeline explained |
| `docs/architecture-aws-lambda.md` | AWS Lambda architecture and deployment |
| `docs/architecture-diagrams.md` | Diagrams: API, ingestion, pipeline, cloud |
| `docs/tech-specifications.md` | Full tech spec: stack, data model, APIs |
| `docs/agent-tool-definitions.md` | LangGraph tool specs (search, metrics, report, S3) |
| `docs/database-schema.md` | Documents index, extracted docs, ChromaDB, outputs |
| `docs/gpt-store-and-claude-mcp-setup.md` | Custom GPT Actions and Claude MCP setup |
| `docs/dashboard-requirements.md` | Streamlit dashboard feature spec |
