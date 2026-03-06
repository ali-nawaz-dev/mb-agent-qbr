## QBR Creator Agent

The **QBR Creator** automatically generates Quarterly Business Review (QBR) PowerPoint decks for each brand using last‑quarter performance data plus historical context, following an MB‑approved design and narrative structure.

### Features

- **Template governance**: Uses an MB‑approved PowerPoint master (fonts, colors, layouts, chart styles, spacing) and a standard QBR outline.
- **Brand‑safe decks**: Every generated deck conforms to the master; slides are created only from approved layouts.
- **Data ingestion & normalization**: Loads quarterly exports (CSV/XLSX/Parquet/DB) and maps them into a canonical KPI schema.
- **Metric selection & trends**: Picks baseline KPIs and high‑signal metrics per brand, performs QoQ/MoM trend analysis, and detects spikes/drops.
- **Narrative generation**: Produces short, brand‑aware explanations for why each insight matters.
- **Deck generation**: Builds `.pptx` decks with charts, tables, narrative text, and an executive summary, aligned to the outline template.
- **Insights log**: Emits a structured JSON/CSV log listing each insight, supporting datapoints, and slide placement for auditability.

### Project structure (high level)

- `qbr_agent/` – core Python package
  - `pipeline.py` – **seven-step workflow** (see `docs/workflow-seven-steps.md`): ingest → DQ (light AI) → metric selection & insights (AI) → trend analysis (AI + eng) → narrative drafting (AI) → PPTX assembly → insights log.
  - `models.py` – data models for brands, metrics, insights, deck content, KPI snapshots, and trend views.
  - `ingest.py` – Step 1: ingestion, normalization, data quality detection.
  - `history_service.py` – Step 4 (engineering): trend computation (QoQ/MoM, spikes/drops).
  - `snapshot_store.py` – save/load KPI snapshots for historical context.
  - `trend_views.py` – structured trend views and callouts.
  - `reasoning_adapter.py` – **Step 3 (AI core)**: metric selection & insight generation; implement and configure `config/ai_config.yaml` (Dev/Stage/Production, reasoning model).
  - `deck_assembler.py` – Step 6: PowerPoint generation from master template.
  - `insights_log.py` – Step 7: JSON/CSV insights log.
  - `main.py` – CLI; runs `run_pipeline(config)`.
- `dashboard/` – overview dashboard (Streamlit) for template, ingestion, metrics, trends, deck, insights log, and execution.
- `config/` – YAML/JSON configuration
  - `field_mapping.yaml` – mapping raw data fields to canonical schema.
  - `baseline_kpis.yaml` – baseline KPIs per brand segment.
  - `qbr_outline.yaml` – standard QBR outline and slide types.
  - `ai_config.yaml` – **AI layer**: environment (dev/stage/production), reasoning model per env (for AWS and free-alternative in dev).
  - `insights_log_schema.json` – schema for the structured insights log.
- `assets/`
  - `qbr_master_template.potx` – MB‑approved PowerPoint master (provide this file).
- `outputs/`
  - `pptx/` – generated decks.
  - `insights_logs/` – JSON/CSV insights logs (JSON includes `trend_views` when using snapshot store).
  - `snapshots/` – KPI snapshots per brand/quarter (when `--snapshot-dir` is set) for prior-QBR and QoQ trend context.

**Workflow:** INPUT (data, master, outline, brand metadata) → **Steps 1–7** → OUTPUT (deck + insights log). See **`docs/workflow-seven-steps.md`** for task types (no AI / light AI / AI) and technical notes. **Step 3** uses the reasoning adapter (OpenAI, Anthropic, or AWS Bedrock per `config/ai_config.yaml`). In **dev** with no API key set, a template fallback runs so the pipeline completes without an LLM; for real AI set `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, or use Bedrock (IAM).

### Prerequisites

- Python 3.10+ recommended.
- **Install dependencies** (use a virtual environment so system Python is not modified):

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

- Run the CLI with the venv Python so all dependencies are available:

```bash
.venv/bin/python -m qbr_agent.main ...   # or, after activating: python -m qbr_agent.main ...
```

- Place the MB‑approved PowerPoint master file at:

```text
assets/qbr_master_template.potx
```

This file defines the allowed layouts, fonts, colors, and chart styles.

### AI layer and API keys

The only AI in the pipeline is **Step 3** (metric selection and insight generation), configured in `config/ai_config.yaml`.

| Situation | API key required? | Behavior |
|-----------|--------------------|----------|
| **Dev, no key** | No | Pipeline runs using a **template fallback**: simple insights are built from trend data (e.g. “Revenue increased by 12% in 2024Q4 for Brand X”). No LLM is called; no cost. |
| **Dev, with key** | Yes | Uses the configured provider (OpenAI, Anthropic, or Bedrock) for real metric selection and “why it matters” narrative. |
| **Stage / Production** | Yes (or AWS IAM) | Same as above; typically Bedrock (IAM) or your chosen provider. |

**Environment variables (when using real AI):**

- **OpenAI:** `OPENAI_API_KEY`
- **Anthropic:** `ANTHROPIC_API_KEY`
- **AWS Bedrock:** Uses AWS credentials (e.g. `~/.aws/credentials` or IAM role); no API key in env. Optionally set `AWS_REGION` or set `aws_region` in `ai_config.yaml`.

**Where to provide API keys:** Keys are read from the **environment** only (not from `ai_config.yaml` or any config file). Set them in the same shell you use to run the CLI:

```bash
# One-time in your terminal (replace with your real key)
export OPENAI_API_KEY="sk-..."
# or for Anthropic
export ANTHROPIC_API_KEY="sk-ant-..."

# Then run the pipeline
.venv/bin/python -m qbr_agent.main --brand-id BRAND123 ...
```

Alternatively, put your keys in a **`.env`** file in the project root (see the included `.env` template). The CLI loads `.env` automatically when you run `python -m qbr_agent.main`, so you don’t need to `export` in the shell. **Do not commit API keys**; `.env` is in `.gitignore`.

**Summary:** You can run the full pipeline without any API key in **dev** (template fallback). For real AI output, set the appropriate key or use Bedrock with AWS credentials.

### Data inputs

Each **generation run** expects, at minimum:

- A **quarterly dataset export** for a single brand (CSV/XLSX/Parquet or a DB source) containing:
  - Brand identifier, brand name, segment.
  - Time period columns (month, quarter, year).
  - KPI value columns (e.g. revenue, spend, impressions, conversions, ROAS, etc.).
  - Optional dimensions (channel, region, campaign, product).
- Access to **historical KPI snapshots** and/or **prior QBRs** for the brand to compute trends.

The ingestion layer will normalize this into a canonical fact table keyed by `(brand_id, period, metric_id)`, plus a metric dimension with definitions and units.

### Quickstart (CLI example)

After creating/activating the venv and installing dependencies (see Prerequisites), and providing the template:

```bash
.venv/bin/python -m qbr_agent.main \
  --brand-id BRAND123 \
  --quarter 2024Q4 \
  --input sample_data/BRAND123_2024Q4.csv \
  --output-dir outputs \
  --snapshot-dir outputs/snapshots \
  --history-horizon 4
```

This will:

- Ingest and normalize the input file.
- Load **historical KPI snapshots** from `outputs/snapshots` (if any) for the brand and merge with current data for **QoQ and trend views**.
- Compute trends (QoQ/MoM, spikes/drops), build **trend views** and narrative callouts, and generate insights.
- Assemble a PowerPoint deck from the master template.
- Write a `.pptx` under `outputs/pptx/`, JSON and CSV **insights logs** (with `trend_views`) under `outputs/insights_logs/`, and **save a KPI snapshot** for this quarter under `outputs/snapshots/` for the next run.

### Overview dashboard

A **dashboard** gives an overview of each requirement: template governance, ingestion, metric selection, **historical snapshots and trend views**, deck generation, insights log, and execution. See **`docs/dashboard-requirements.md`** for the spec.

Run the Streamlit dashboard from the project root:

```bash
streamlit run dashboard/overview.py
```

It reads from local `config/`, `outputs/`, and `assets/` to show template status, baseline KPIs, last run’s insights and trend views, snapshot availability, and output counts.

### MCP / GPT Store integration (agent as a tool server)

The project includes an **MCP server wrapper** so GPT Store apps and other MCP-compatible clients can call the QBR pipeline as a tool.

- MCP server module: `qbr_agent/mcp_server.py` (uses `mcp.server.fastmcp.FastMCP`).
- Tool exposed: `run_qbr(brand_id, quarter, input_path, output_dir='outputs', snapshot_dir='outputs/snapshots', ...)` – runs the seven-step workflow and returns paths plus a small insights preview.
- API keys: same as the CLI – loaded from environment / `.env` (see **AI layer and API keys** above).

Run the MCP server over stdio (for local development or as a process behind a connector):

```bash
.venv/bin/python -m qbr_agent.mcp_server
```

From there, configure your GPT Store app / connector with an MCP manifest that points to this process as a stdio MCP server and wires the `run_qbr` tool into your agent.

See **`docs/ai-and-mcp-integration.md`** for a full overview of the AI layer, API keys, `.env`, the MCP server, and an example MCP manifest snippet.

### Next steps

- Use `--snapshot-dir` and `--history-horizon` so each run saves a KPI snapshot and loads prior quarters for true QoQ and trend callouts.
- Wire this package into your preferred scheduler (e.g. cron, Airflow, EventBridge) to run QBR generation for all active brands each quarter.
- Connect ingestion to your real data warehouse / exports by customizing `config/field_mapping.yaml` and the ingestion adapters in `qbr_agent/ingest.py`.
- For production on AWS Lambda, see **`docs/architecture-aws-lambda.md`** (includes snapshot store on S3 and dashboard backend).  
**Architecture, sequence, and pipeline diagrams** (Mermaid, GitHub-renderable): **`docs/architecture-diagrams.md`**.

