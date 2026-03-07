# QBR Creator – Agent Tool Definitions (LangGraph / CrewAI Ready)

Canonical definitions for the QBR agent tools. Use these to wire the same tools into **LangGraph** (as in this repo) or **CrewAI** (agent tool schema).

---

## 1. Tool list overview

| Tool name | Purpose | When to use |
|-----------|---------|-------------|
| `search_docs` | Semantic search over uploaded documents | User asks about content, metrics, or “what do we have?” |
| `get_metrics` | Get metrics for a brand/quarter or list available brand/quarters | Before generating a report or when user asks for numbers |
| `chart_summary` | Summarize metric data for a chart | When user asks for a chart or visualization summary |
| `run_qbr_report` | Run the full QBR pipeline and produce a deck | User asks to generate a QBR/report for a brand and quarter |
| `list_s3` | List CSV/Excel files in an S3 bucket prefix | User wants to see what’s in an S3 folder |
| `load_s3` | Load CSV/Excel from S3 into the store and index | User wants to use S3 data for search or reports |

---

## 2. Definitions (LangGraph / CrewAI style)

### 2.1 search_docs

- **Name:** `search_docs`
- **Description:** Search uploaded documents by meaning. Use for questions like "revenue Q3", "customer growth".
- **Parameters:**
  - `query` (string, required): Natural-language search query.
  - `n_results` (integer, optional, default: 5): Max number of result snippets to return.
- **Returns:** String: newline-separated snippets in the form `[doc_id] text...`, or "No matching documents found."
- **Example call:** `search_docs(query="revenue 2024Q4", n_results=5)`

---

### 2.2 get_metrics

- **Name:** `get_metrics`
- **Description:** Get metrics for a brand/quarter from stored data, or list available brand/quarters. Use before generating a report.
- **Parameters:**
  - `brand_id` (string, optional): Brand identifier (e.g. BRAND123). If empty with `quarter` empty, returns list of available (brand_id, quarter).
  - `quarter` (string, optional): Quarter label (e.g. 2024Q4). If empty with `brand_id` empty, returns list of available (brand_id, quarter).
  - `query` (string, optional): Unused; reserved for future filtering.
- **Returns:** String (JSON): Either `{ "brand_id", "quarter", "metrics": { metric_id: value } }` or `{ "available_brand_quarters": [ { "brand_id", "quarter", "sources": [...] } ], "query_hint" }`.
- **Example call:** `get_metrics(brand_id="BRAND123", quarter="2024Q4")` or `get_metrics()` to list available.

---

### 2.3 chart_summary

- **Name:** `chart_summary`
- **Description:** Summarize metric data for a chart. Pass a dict with 'metrics' or key-value pairs.
- **Parameters:**
  - `data` (dict, required): Object containing at least `metrics` (dict of metric_id → value) or key-value metric pairs.
- **Returns:** String (or stringified dict): Chart-type summary, e.g. type, categories, values, summary text.
- **Example call:** `chart_summary(data={"metrics": {"revenue": 100, "spend": 50}})`

---

### 2.4 run_qbr_report

- **Name:** `run_qbr_report`
- **Description:** Generate a full QBR PowerPoint report for a brand and quarter. Use after data is uploaded or metrics are available.
- **Parameters:**
  - `brand_id` (string, required): Brand identifier (e.g. BRAND123).
  - `quarter` (string, required): Quarter label (e.g. 2024Q4).
  - `input_path` (string, optional): Explicit path to CSV/Excel. If empty, resolver uses uploads by brand/quarter or builds from store.
  - `output_dir` (string, optional): Directory for outputs (pptx, insights_logs, snapshots). Default from app settings.
- **Returns:** String: On success, "Report generated. Download: /download/deck/{brand_id}/{quarter}". On error, "Error: {message}".
- **Example call:** `run_qbr_report(brand_id="BRAND123", quarter="2024Q4")`

---

### 2.5 list_s3

- **Name:** `list_s3`
- **Description:** List CSV/Excel files in an S3 folder (e.g. prefix 'reports/2024Q4').
- **Parameters:**
  - `bucket` (string, required): S3 bucket name.
  - `prefix` (string, optional): Prefix (folder path), e.g. "reports/2024Q4". Empty for bucket root.
- **Returns:** String (JSON): `{ "bucket", "prefix", "files": [ key, ... ], "count" }`. Empty or failed list if no files or S3 error.
- **Example call:** `list_s3(bucket="my-bucket", prefix="reports/2024Q4")`

---

### 2.6 load_s3

- **Name:** `load_s3`
- **Description:** Load CSV/Excel from S3 folder; then use get_metrics or run_qbr_report for loaded brand/quarter.
- **Parameters:**
  - `bucket` (string, required): S3 bucket name.
  - `prefix` (string, optional): Prefix (folder path). All objects under this prefix with suffix .csv, .xlsx, or .xls are downloaded, parsed, and indexed.
- **Returns:** String (JSON): `{ "bucket", "prefix", "loaded": [ { "key", "doc_id", "brand_id", "quarter", "filename" }, ... ], "count" }` or error message in `loaded`/`error`.
- **Example call:** `load_s3(bucket="my-bucket", prefix="reports/2024Q4")`

---

## 3. LangChain / LangGraph usage (current codebase)

Tools are built with `@tool` from `langchain_core.tools` and bound to the LLM with `llm.bind_tools(tools)`. The graph uses a single agent node and a `ToolNode(tools)`; edges: START → agent → (tools | end) → agent | END.

```python
# Example: how tools are bound (agent/graph.py)
from langchain_core.tools import tool
from agent.tools import search_documents, analyze_metrics, generate_chart, generate_qbr_report, list_s3_folder, load_s3_folder

@tool
def search_docs(query: str, n_results: int = 5) -> str:
    """Search uploaded documents by meaning. Use for questions like 'revenue Q3', 'customer growth'."""
    results = search_documents(query, n_results=n_results)
    ...
```

---

## 4. CrewAI-style tool schema (JSON)

You can expose the same capabilities to a CrewAI agent by defining tools with the same names, descriptions, and parameters. Example schema for one tool (CrewAI expects a name and description; parameters can be passed as a list of dicts or via Pydantic):

```json
{
  "name": "run_qbr_report",
  "description": "Generate a full QBR PowerPoint report for a brand and quarter. Use after data is uploaded or metrics are available.",
  "parameters": {
    "type": "object",
    "properties": {
      "brand_id": { "type": "string", "description": "Brand identifier (e.g. BRAND123)" },
      "quarter": { "type": "string", "description": "Quarter label (e.g. 2024Q4)" },
      "input_path": { "type": "string", "description": "Optional explicit path to CSV/Excel" },
      "output_dir": { "type": "string", "description": "Optional output directory" }
    },
    "required": ["brand_id", "quarter"]
  }
}
```

Repeat for `search_docs`, `get_metrics`, `chart_summary`, `list_s3`, `load_s3` with their parameters above.

---

## 5. Suggested tool-use order for “generate a QBR” flow

1. If user says “from S3” or names a bucket/prefix: `list_s3` → `load_s3` (then optionally `get_metrics` to confirm).
2. If user says “from this file” or “from upload”: use recent_upload context (brand_id, quarter) and skip search.
3. If user only gives a filename like BRAND123_2024Q4.csv: parse to brand_id and quarter, then call `run_qbr_report`.
4. Otherwise: `get_metrics(brand_id="", quarter="")` to list available data, then `run_qbr_report(brand_id, quarter)` for the chosen brand/quarter.

These definitions are **LangGraph and CrewAI ready** in the sense that names, descriptions, and parameters match the implementation in `agent/tools.py` and `agent/graph.py`.
