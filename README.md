# QBR Creator

**QBR Creator** generates Quarterly Business Review (QBR) PowerPoint decks from quarterly data. You use it via the **chat-style AI agent** (upload data, ask in natural language, get reports) or via the **CLI**. The agent runs a fixed **seven-step pipeline** (ingest → quality → insights → trends → narrative → deck → insights log) under the hood.

---

## Quick start

1. **Clone and install** (Python 3.10+):

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. **Add the PowerPoint master** (required for deck generation):

```text
assets/qbr_master_template.potx
```

3. **Start the API** (from project root):

```bash
PYTHONPATH=. .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. **Open the chat UI:** [http://localhost:8000](http://localhost:8000)

   - **Upload** a CSV or Excel file (e.g. `data/samples/BRAND123_2024Q4.csv`).
   - Ask: *"Generate a QBR report for BRAND123 for 2024Q4"* (or *"generate a report from this file"*).
   - Download the generated deck from the link in the reply.

**API keys (optional for chat):** Set `OPENAI_API_KEY` in `.env` for the agent to answer and run reports. With no key, upload and document list still work; the agent needs a key to reply. See [Configuration](#configuration) below.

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

The agent uses **LangGraph** and tools: `search_docs`, `get_metrics`, `chart_summary`, `run_qbr_report`, `list_s3`, `load_s3`. Parsed data is stored in `data_store/` and indexed in **ChromaDB** for semantic search.

---

## How it works

- **Pipeline** (`qbr_agent/`): ingest → data quality → metric selection & insights (AI) → trend analysis → narrative → PPTX assembly → insights log. See `docs/workflow-seven-steps.md`.
- **Agent** (`app/`, `agent/`, `parsers/`, `store/`): FastAPI app, document parsers, structured + vector store, LangGraph agent. The **generate QBR report** tool invokes the pipeline.
- **Config** (`config/`): `field_mapping.yaml`, `ai_config.yaml`, `qbr_outline.yaml`, etc.

### Project layout (high level)

| Path | Purpose |
|------|---------|
| `app/` | FastAPI app, static chat UI, upload/ask/download. |
| `agent/` | LangGraph agent, tool definitions (search, metrics, report, S3). |
| `parsers/` | CSV, Excel, PPT, PDF, TXT → normalized extracted docs. |
| `store/` | Structured JSON index, ChromaDB vector store, S3 client. |
| `qbr_agent/` | Seven-step pipeline (ingest, reasoning_adapter, deck_assembler, etc.). |
| `config/` | field_mapping, ai_config, qbr_outline, baseline_kpis. |
| `assets/` | `qbr_master_template.potx` (required for decks). |
| `outputs/` | Generated `pptx/`, insights_logs/, snapshots/. |
| `dashboard/` | Streamlit overview (template, metrics, trends, execution). |

---

## Configuration

### API keys and .env

- **Chat agent:** Needs an LLM key to answer and run reports. Set **`OPENAI_API_KEY`** (recommended; uses gpt-4o-mini) or **`ANTHROPIC_API_KEY`** in `.env`. Keys are loaded from the environment (and from `.env` when the app loads it).
- **Pipeline (Step 3):** Uses `config/ai_config.yaml` (environment: dev/stage/production). In **dev** with **no** API key set, the pipeline uses a **template fallback** (no LLM, no cost). For real insights, set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, or use Bedrock (IAM).
- **Optional:** `QBR_AGENT_MODEL=anthropic` to force Claude for chat; default is OpenAI gpt-4o-mini.  
  **Cost:** See [Reducing AI cost](#reducing-ai-cost) below.
- **GPT Store / connectors:** When hosting the API for Custom GPT Actions or Zapier/n8n, set `QBR_PUBLIC_URL` (e.g. `https://your-app.fly.dev`) and optionally `QBR_API_KEY` for auth. See **`docs/gpt-store-and-connectors.md`**.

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
.venv/bin/python -m qbr_agent.main \
  --brand-id BRAND123 \
  --quarter 2024Q4 \
  --input data/samples/BRAND123_2024Q4.csv \
  --output-dir outputs \
  --snapshot-dir outputs/snapshots \
  --history-horizon 4
```

Runs the seven-step pipeline and writes `outputs/pptx/`, insights logs, and snapshots. API keys: same as above (or no key in dev for template fallback).

### Dashboard (Streamlit)

```bash
streamlit run dashboard/overview.py
```

Overview of template, ingestion, metrics, trend views, and execution. See `docs/dashboard-requirements.md`.

---

## Next steps and docs

- **System architecture:** `docs/system-architecture.md` – full system diagram, data flow, deployment view
- **Database schema:** `docs/database-schema.md` – documents index, extracted docs, ChromaDB, outputs
- **Backend folder structure:** `docs/backend-folder-structure.md` – directory layout and roles
- **Agent tool definitions:** `docs/agent-tool-definitions.md` – LangGraph / CrewAI ready tool specs
- **GPT Store and connectors:** `docs/gpt-store-and-connectors.md` – Use the agent from Custom GPT Actions or HTTP connectors (Zapier, n8n, etc.)
- **Workflow and pipeline:** `docs/workflow-seven-steps.md`
- **Architecture and diagrams:** `docs/architecture-diagrams.md`
- **AI agent restructure:** `docs/qbr-ai-agent-restructure-review.md`
- **Production (e.g. Lambda, S3):** `docs/architecture-aws-lambda.md`

Use `--snapshot-dir` and `--history-horizon` in the CLI (or equivalent in your runner) for QoQ and trend context. Connect ingestion to your warehouse by customizing `config/field_mapping.yaml` and `qbr_agent/ingest.py`.
