# QBR Creator – Database Schema

The backend uses **file-based storage** (JSON) and **ChromaDB** for vectors. There is no relational database. This document describes the logical schema and file layouts.

---

## 1. Overview

| Store | Location | Purpose |
|-------|----------|---------|
| **Documents index** | `data_store/documents.json` | List of ingested documents (doc_id, filename, brand_id, quarter, etc.). |
| **Extracted documents** | `data_store/extracted/{doc_id}.json` | Full extracted content per document (metrics, raw_text, tables, metadata). |
| **Vector store** | `data_store/chroma/` | ChromaDB persistence; collection `qbr_documents` for semantic search. |
| **Uploads** | `uploads/{doc_id}/` and `uploads/{brand_id}/{quarter}/` | Raw uploaded files and copies by brand/quarter for pipeline input. |
| **Outputs** | `outputs/pptx/`, `outputs/insights_logs/`, `outputs/snapshots/` | Generated decks, insights logs, KPI snapshots. |

---

## 2. Documents index (`documents.json`)

Single JSON array of document records. Written by `store.structured.save_extracted()`; read by `list_documents()`.

| Field | Type | Description |
|-------|------|-------------|
| `doc_id` | string (UUID) | Unique document identifier. |
| `original_filename` | string | Original file name (e.g. `BRAND123_2024Q4.csv`). |
| `source_path` | string | Path or URI (e.g. `uploads/.../file.csv` or `s3://bucket/key`). |
| `source_type` | string | `csv` \| `excel` \| `pptx` \| `pdf` \| `txt`. |
| `quarter` | string \| null | Derived quarter (e.g. `2024Q4`). |
| `brand_id` | string \| null | Derived brand identifier. |
| `brand_name` | string \| null | Derived brand name. |

**Example:**

```json
[
  {
    "doc_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "original_filename": "BRAND123_2024Q4.csv",
    "source_path": "/path/to/uploads/a1b2c3.../BRAND123_2024Q4.csv",
    "source_type": "csv",
    "quarter": "2024Q4",
    "brand_id": "BRAND123",
    "brand_name": "Brand 123"
  }
]
```

---

## 3. Extracted document (`extracted/{doc_id}.json`)

One JSON file per document. Schema matches **ExtractedDocument** in `parsers/schemas.py`.

| Field | Type | Description |
|-------|------|-------------|
| `source_path` | string | Path or URI of source file. |
| `source_type` | string | `csv` \| `excel` \| `pptx` \| `pdf` \| `txt`. |
| `quarter` | string \| null | E.g. `2024Q4`. |
| `brand_id` | string \| null | Brand identifier. |
| `brand_name` | string \| null | Brand name. |
| `metrics` | object | Map of `metric_id` (or name) → numeric value. |
| `slides` | string[] | Slide titles or text blocks (PPT/PDF). |
| `raw_text` | string | Concatenated text for search (truncated in parsers). |
| `tables` | array | List of `{ "columns": [...], "rows": [...] }`. |
| `metadata` | object | Parser-specific metadata. |

**Example (CSV):**

```json
{
  "source_path": "/path/to/uploads/.../BRAND123_2024Q4.csv",
  "source_type": "csv",
  "quarter": "2024Q4",
  "brand_id": "BRAND123",
  "brand_name": "Brand 123",
  "metrics": {
    "revenue": 125000.0,
    "impressions": 5000000
  },
  "slides": [],
  "raw_text": "brand_id,brand_name,period,...",
  "tables": [{ "columns": ["brand_id", "metric_id", "value"], "rows": [...] }],
  "metadata": {}
}
```

---

## 4. Vector store (ChromaDB)

- **Collection:** `qbr_documents`.
- **Storage:** `data_store/chroma/` (PersistentClient).
- **Embeddings:** ChromaDB default (local); no external embedding API by default.

**Per chunk:**

| Concept | Implementation |
|--------|-----------------|
| **ID** | `{doc_id}_{chunk_idx}` (e.g. `a1b2c3..._0`). |
| **Document** | Text chunk (up to 500 chars, overlap 50). |
| **Metadata** | `doc_id`, `chunk_idx`, plus any scalar metadata passed at index time: `filename`, `quarter`, `brand_id` (all stored as strings; nulls as `""`). |

**Indexing:** `store.vector_store.add_document(doc_id, text, metadata)`.  
**Query:** `store.vector_store.search_documents(query, n_results)` returns list of `{ doc_id, text, distance, metadata }`.

---

## 5. Uploads directory layout

| Path | Purpose |
|------|---------|
| `uploads/{doc_id}/{filename}` | Original uploaded file per document. |
| `uploads/{brand_id}/{quarter}/{filename}` | Copy of file by brand/quarter for pipeline discovery (when `brand_id` and `quarter` are known at upload). |

Pipeline and `generate_qbr_report` resolve input by: explicit path → `uploads/{brand_id}/{quarter}/*.csv` → `uploads/*.csv` → build minimal CSV from structured store.

---

## 6. Outputs (generated artifacts)

| Path | Content |
|------|---------|
| `outputs/pptx/{brand_id}_{quarter}_*.pptx` | Generated QBR PowerPoint decks. |
| `outputs/insights_logs/{brand_id}_{quarter}_insights.json` | Insights + trend views (JSON). |
| `outputs/insights_logs/{brand_id}_{quarter}_insights.csv` | Same insights in CSV. |
| `outputs/snapshots/{brand_id}/{quarter}.json` | KPI snapshot for the quarter (when `--snapshot-dir` is used). |

---

## 7. Entity relationship (logical)

```mermaid
erDiagram
  DOCUMENT_INDEX ||--o{ EXTRACTED_DOC : "1:1 per doc_id"
  DOCUMENT_INDEX {
    string doc_id PK
    string original_filename
    string source_path
    string source_type
    string quarter
    string brand_id
    string brand_name
  }

  EXTRACTED_DOC {
    string source_path
    string source_type
    string quarter
    string brand_id
    string brand_name
    object metrics
    array slides
    string raw_text
    array tables
  }

  VECTOR_CHUNK {
    string id "doc_id_chunk_idx"
    string doc_id FK
    string text
    int chunk_idx
    string filename
    string quarter
    string brand_id
  }

  DOCUMENT_INDEX ||--o{ VECTOR_CHUNK : "1:many chunks"
```

---

## 8. Pipeline-specific models (in-memory)

The seven-step pipeline uses in-memory models from `qbr_agent/models.py` (e.g. `Brand`, `KPIRecord`, `Insight`, `DeckModel`). These are not persisted as a separate store; they are built from ingested data and config, then used to produce outputs (pptx, insights log, optional snapshots). Snapshot files under `outputs/snapshots/` follow the pipeline’s snapshot schema (see `qbr_agent/snapshot_store.py`).
