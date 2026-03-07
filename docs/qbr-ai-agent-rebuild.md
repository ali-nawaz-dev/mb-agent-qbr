# QBR AI Agent – Rebuild Overview

This document describes the **rebuilt AI agent** that sits on top of the existing QBR pipeline: user requests → agent reasoning → tool selection → data retrieval / analysis → response.

---

## 1. What Was Added

| Layer | Purpose |
|-------|--------|
| **app/** | FastAPI app: `POST /upload`, `GET /documents`, `POST /ask` |
| **parsers/** | Document parsers: CSV, Excel (.xlsx), PPT (.pptx), PDF, TXT → normalized `ExtractedDocument` |
| **store/** | Structured store (JSON index + extracted docs) and vector store (ChromaDB) for semantic search |
| **agent/** | LangGraph agent with tools: search_documents, analyze_metrics, generate_chart, generate_qbr_report |

The existing **qbr_agent/** pipeline is unchanged and is invoked by the **generate_qbr_report** tool when the user asks to generate a QBR.

---

## 2. Flow

1. **Upload** → File stored under `uploads/` → Parser runs → Extracted JSON saved in `data_store/extracted/` and indexed in `data_store/documents.json` → Text chunks added to ChromaDB for semantic search.
2. **Ask** → User sends a question (e.g. “Generate a QBR for BRAND123, 2024Q4”) → LangGraph agent receives it → LLM may call tools: search_docs, get_metrics, chart_summary, run_qbr_report → Tool results fed back to the LLM → Final answer returned.

---

## 3. How to Run

### 3.1 Install dependencies

From project root (with venv activated):

```bash
pip install -r requirements.txt
```

This adds FastAPI, uvicorn, LangGraph, LangChain (OpenAI/Anthropic), ChromaDB, openpyxl, pdfplumber.

### 3.2 Start the API

```bash
PYTHONPATH=. uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

(Use `.venv/bin/uvicorn` if you don’t activate the venv.)

### 3.3 Upload a document

```bash
curl -X POST http://localhost:8000/upload -F "file=@sample_data/BRAND123_2024Q4.csv"
```

### 3.4 Ask the agent

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What metrics do we have for BRAND123?"}'
```

Or:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Generate a QBR report for BRAND123 for 2024Q4"}'
```

---

## 4. Agent Tools (internal)

| Tool | Description |
|------|-------------|
| **search_docs** | Semantic search over uploaded documents (ChromaDB). |
| **get_metrics** | List or get metrics for a brand/quarter from the structured store. |
| **chart_summary** | Summarize metric data for charts. |
| **run_qbr_report** | Run the full seven-step QBR pipeline (existing code); returns deck path. |

---

## 5. Config and env

- **API keys:** Same as before. Set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in `.env` (or environment). The agent uses these for the reasoning LLM and (if used) embeddings.
- **ChromaDB:** Uses its default embedding when no OpenAI key is set; stores data under `data_store/chroma/`.
- **Existing pipeline:** Still configured via `config/ai_config.yaml`, `config/field_mapping.yaml`, and `assets/qbr_master_template.potx`.

---

## 6. Optional: CLI pipeline only

If you only want the original pipeline (no API, no agent):

```bash
.venv/bin/python -m qbr_agent.main --brand-id BRAND123 --quarter 2024Q4 --input sample_data/BRAND123_2024Q4.csv --output-dir outputs --snapshot-dir outputs/snapshots
```

The rebuild does not replace this; it adds an API and an agent that can call it via the **run_qbr_report** tool.
