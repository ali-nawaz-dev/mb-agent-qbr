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
  - `models.py` – data models for brands, metrics, insights, deck content, KPI snapshots, and trend views.
  - `ingest.py` – ingestion + normalization + data quality checks.
  - `history_service.py` – trend computation (QoQ/MoM, spikes/drops).
  - `snapshot_store.py` – save/load KPI snapshots and prior-QBR references for historical context.
  - `trend_views.py` – structured trend views and narrative callouts for the deck and insights log.
  - `narrative_prompts.py` – narrative/insight generation (LLM-ready).
  - `deck_assembler.py` – PowerPoint generation bound to the MB master template.
  - `insights_log.py` – JSON/CSV export for insights and trend views.
  - `main.py` – entrypoint/CLI for per‑brand QBR generation.
- `dashboard/` – overview dashboard (Streamlit) for template, ingestion, metrics, trends, deck, insights log, and execution.
- `config/` – YAML/JSON configuration
  - `field_mapping.yaml` – mapping raw data fields to canonical schema.
  - `baseline_kpis.yaml` – baseline KPIs per brand segment.
  - `qbr_outline.yaml` – standard QBR outline and slide types.
  - `insights_log_schema.json` – schema for the structured insights log.
- `assets/`
  - `qbr_master_template.potx` – MB‑approved PowerPoint master (provide this file).
- `outputs/`
  - `pptx/` – generated decks.
  - `insights_logs/` – JSON/CSV insights logs (JSON includes `trend_views` when using snapshot store).
  - `snapshots/` – KPI snapshots per brand/quarter (when `--snapshot-dir` is set) for prior-QBR and QoQ trend context.

### Prerequisites

- Python 3.10+ recommended.
- Install dependencies:

```bash
pip install -r requirements.txt
```

- Place the MB‑approved PowerPoint master file at:

```text
assets/qbr_master_template.potx
```

This file defines the allowed layouts, fonts, colors, and chart styles.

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

After installing dependencies and providing the template:

```bash
python3 -m qbr_agent.main \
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

### Next steps

- Use `--snapshot-dir` and `--history-horizon` so each run saves a KPI snapshot and loads prior quarters for true QoQ and trend callouts.
- Wire this package into your preferred scheduler (e.g. cron, Airflow, EventBridge) to run QBR generation for all active brands each quarter.
- Connect ingestion to your real data warehouse / exports by customizing `config/field_mapping.yaml` and the ingestion adapters in `qbr_agent/ingest.py`.
- For production on AWS Lambda, see **`docs/architecture-aws-lambda.md`** (includes snapshot store on S3 and dashboard backend).  
**Architecture, sequence, and pipeline diagrams** (Mermaid, GitHub-renderable): **`docs/architecture-diagrams.md`**.

