# QBR AI Agent – Requirements Review & Restructuring Plan

This document reviews the external requirements file (**QBR AI Agent – System Requirements & Architecture**) against the current QBR Creator codebase and outlines how to restructure the agent into a **real AI agent** (conversational, tool-using, multi-document, vector-backed).

---

## 1. Requirements Doc Summary

The requirements describe an **AI Business Analyst Agent** that:

| Aspect | Requirement |
|--------|-------------|
| **Flow** | User Request → Agent Reasoning → Tool Selection → Data Retrieval → Analysis → Response (not a fixed pipeline) |
| **Input** | Multi-format: PPT/PPTX, Excel, CSV, PDF, TXT, optional images (OCR) |
| **Storage** | S3 (raw) → Parsing → Structured Data Store (PostgreSQL/JSON) → **Vector Knowledge DB** (Pinecone/Qdrant/pgvector) |
| **Brain** | Reasoning engine that understands queries, selects tools, retrieves data, analyzes, answers |
| **Tools** | `search_documents`, `analyze_metrics`, `generate_chart`, `generate_qbr_report` |
| **Memory** | Previous QBRs, company goals, past analysis |
| **Interaction** | User asks: "Why did revenue drop?", "Generate QBR slides", "Which product grew fastest?" |
| **Output** | QBR reports (PowerPoint, PDF, dashboard), answers to business questions |
| **Tech** | FastAPI, S3, PostgreSQL, pgvector/Qdrant, LangGraph/CrewAI/Semantic Kernel, Celery/Redis or Lambda |

**MVP scope (from doc):** File uploads → Document parsing → Structured metric extraction → AI insight generation → QBR PDF generation.

---

## 2. Current QBR Creator vs Requirements

### 2.1 What We Have Today

| Component | Current state |
|-----------|----------------|
| **Flow** | Fixed pipeline: Input file → Step 1–7 → Deck + insights log. No conversational loop, no tool selection. |
| **Input** | Primarily **CSV** (single brand/quarter). Ingestion is column-mapped; no PPT/PDF/Excel parsing in codebase. |
| **Storage** | File-based: `outputs/pptx`, `outputs/insights_logs`, `outputs/snapshots`. No S3, no PostgreSQL, no vector DB. |
| **AI** | Single LLM call in **Step 3** (metric selection + “why it matters”). Dev fallback = template insights. No agentic loop. |
| **Tools** | One MCP tool: `run_qbr(brand_id, quarter, input_path, ...)`. No `search_documents`, `analyze_metrics`, `generate_chart` as separate tools. |
| **Memory** | KPI snapshots (JSON files) for prior quarters; no vector memory, no “company goals” or conversational history. |
| **User interaction** | CLI / MCP: user supplies brand, quarter, file path. No natural-language questions like “Why did revenue drop?” |
| **Output** | .pptx deck + JSON/CSV insights log. No PDF report, no dashboard API. |

### 2.2 Gap Summary

| Requirement | Gap |
|-------------|-----|
| **Agent flow** | We have a **pipeline**, not an **agent**: no reasoning loop, no tool selection, no “answer user question” path. |
| **Multi-format ingestion** | We only ingest CSV (and optionally pick from folder). No PPT, Excel, PDF, TXT parsers. |
| **Vector knowledge base** | Missing. No semantic search over documents or past QBRs. |
| **Structured data store** | We use files (snapshots, insights JSON). No PostgreSQL or central metric store. |
| **Agent tools** | We expose one pipeline-invocation tool. Missing: `search_documents`, `analyze_metrics`, `generate_chart`, and a proper `generate_qbr_report` that the agent *chooses* to call. |
| **Memory layer** | Snapshots are data only. No “company goals,” no stored Q&A or agent memory. |
| **User questions** | No handling of “Why did revenue drop?” or “Generate QBR slides” as natural language; we only run a fixed workflow with parameters. |
| **Backend/API** | No FastAPI; we have CLI + Streamlit dashboard + MCP stdio server. |
| **Workers/queue** | No Celery/Redis or Lambda workers; everything is synchronous in one process. |

---

## 3. Restructuring Directions

To align with the requirements and make the system a **real AI agent**, the following restructuring is needed.

### 3.1 Architecture Shift

**From:**  
`User / MCP client` → `run_qbr(brand, quarter, file)` → `Fixed pipeline` → `Deck + log`

**To:**  
`User question / request` → `Agent (reasoning + tool selection)` → `Tools: search_documents, analyze_metrics, generate_chart, generate_qbr_report` → `Data (vector + structured store)` → `Response (answer, report, or deck)`

So the **pipeline** becomes one of several **tools** the agent can invoke; the **agent** is the new top-level orchestrator.

### 3.2 New / Changed Components

| Component | Purpose |
|-----------|---------|
| **Agent runtime** | LangGraph, CrewAI, or Semantic Kernel: maintains state, selects tools, handles multi-turn and memory. |
| **Document parsers** | PPT (python-pptx), Excel (openpyxl/pandas), CSV (existing), PDF (pdfplumber), TXT. Output: normalized JSON per doc. |
| **Upload + storage** | API (FastAPI) for upload → S3 (or local) → queue → parser workers → structured store. |
| **Structured data store** | PostgreSQL (or JSON files initially) for extracted metrics, quarters, brands. |
| **Vector store** | pgvector / Qdrant / Pinecone: index document chunks + past insights for semantic search. |
| **Agent tools** | Implement and expose: `search_documents(query)`, `analyze_metrics(data/query)`, `generate_chart(data)`, `generate_qbr_report(brand, quarter, options)` (current pipeline can back this). |
| **Memory** | Store previous QBR summaries, optional “company goals,” and optionally conversation history for the session. |
| **API layer** | FastAPI: upload endpoint, “ask agent” endpoint (user question → agent run → response). |

### 3.3 What to Reuse from Current Codebase

- **Pipeline (Steps 1–7):** Keep as the core of `generate_qbr_report` (ingest → trends → reasoning adapter → deck assembly → insights log). Optionally generalize Step 1 to accept already-structured JSON from the new parsers.
- **Reasoning adapter:** Continue to use for metric selection and insight narrative; can be called from the agent when generating a QBR report.
- **Deck assembler, insights log, trend views, snapshot store:** Reuse as-is for report/chart generation and consistency.
- **Config:** `ai_config.yaml`, `field_mapping.yaml`, `qbr_outline.yaml` stay relevant; extend for new data sources and agent model if needed.
- **MCP:** Extend the MCP server to expose the new agent tools (search, analyze, generate_chart, generate_qbr_report) so GPT Store / connectors can drive the agent.

---

## 4. Phased Plan

### Phase 1 – MVP (align with requirements §16)

- **File uploads:** FastAPI endpoint + store to S3 or local directory.
- **Document parsing:** Add parsers for Excel and CSV (reuse/adapt current ingest); add PPT (slides/text) and PDF (text/tables) extraction; output normalized JSON.
- **Structured metric extraction:** Persist extracted metrics to a simple store (e.g. JSON files or SQLite first; PostgreSQL later).
- **AI insight generation:** Keep current Step 3 (reasoning adapter) and wire it to “extracted metrics for a brand/quarter” from the new store.
- **QBR output:** Keep .pptx generation; add **PDF export** (e.g. from PPTX or a separate PDF report generator).

Deliverable: Upload → Parse → Store → Run pipeline (or a single “generate report” call) → PPTX + PDF.

### Phase 2 – Agent + tools

- **Agent framework:** Introduce LangGraph (or CrewAI/Semantic Kernel) with a single “agent” that can call tools.
- **Tools:** Implement and register:
  - `search_documents(query)` → query vector store over parsed docs and past insights.
  - `analyze_metrics(data or natural-language query)` → run trend/comparison logic and return summary.
  - `generate_chart(data)` → use existing chart/deck building where applicable.
  - `generate_qbr_report(brand_id, quarter, options)` → invoke current pipeline (or a thin wrapper).
- **Vector store:** Ingest parsed document chunks and past QBR insights into pgvector or Qdrant; wire `search_documents` to it.
- **API:** “Ask” endpoint: user sends a question → agent runs (reasoning + tool calls) → return answer or report link.

Deliverable: User can ask “Why did revenue drop?” or “Generate QBR for Brand X, Q3” and get an answer or report.

### Phase 3 – Memory, scale, product

- **Memory layer:** Store and retrieve “company goals,” previous QBR summaries, and optionally session history for the agent.
- **Scale:** Move parsing to workers (Celery + Redis or Lambda); optional PostgreSQL for all metrics; S3 for raw and generated artifacts.
- **Product features:** Dashboard for uploads and reports; optional predictive/forecasting and alerts (as in requirements §17).

---

## 5. Recommendations

1. **Keep the current pipeline** as the backbone of `generate_qbr_report`; do not rewrite it from scratch. The seven-step workflow and reasoning adapter are the “brain” for QBR content; the agent adds orchestration and tool choice on top.
2. **Adopt an agent framework early** (e.g. LangGraph) so tool selection and reasoning are explicit; then add tools one by one (search → analyze → chart → report).
3. **Add parsers incrementally:** CSV (done) → Excel → PPT (slides/text) → PDF. Normalize all to a common JSON schema so the pipeline and vector index can consume the same structured data.
4. **Introduce the vector store** as soon as you have multiple documents or past QBRs to search; semantic search is what turns the system from “run a report” into “answer my question.”
5. **Document the new architecture** in `docs/` (e.g. update `architecture-diagrams.md` and add an “agent architecture” doc); see `docs/system-architecture.md` and `docs/agent-tool-definitions.md`.

---

## 6. Reference

- **Requirements source:** `qbr_ai_agent_requirements.md` (external).
- **Current workflow:** `docs/workflow-seven-steps.md`, `qbr_agent/pipeline.py`.
- **Current agent:** FastAPI (`app/`) + LangGraph (`agent/`); see `docs/agent-tool-definitions.md`, `docs/system-architecture.md`. (MCP server removed; use the chat API instead.)
- **AI/config:** `config/ai_config.yaml`, `.env` for API keys.
