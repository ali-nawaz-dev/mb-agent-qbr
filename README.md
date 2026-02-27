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
  - `models.py` – data models for brands, metrics, insights, and deck content.
  - `ingest.py` – ingestion + normalization + data quality checks.
  - `history_service.py` – access to historical KPI snapshots / prior QBR metadata.
  - `narrative_prompts.py` – LLM prompt templates and style guide.
  - `deck_assembler.py` – PowerPoint generation bound to the MB master template.
  - `insights_log.py` – JSON/CSV export for insights and audit data.
  - `main.py` – entrypoint/CLI for per‑brand QBR generation.
- `config/` – YAML/JSON configuration
  - `field_mapping.yaml` – mapping raw data fields to canonical schema.
  - `baseline_kpis.yaml` – baseline KPIs per brand segment.
  - `qbr_outline.yaml` – standard QBR outline and slide types.
  - `insights_log_schema.json` – schema for the structured insights log.
- `assets/`
  - `qbr_master_template.potx` – MB‑approved PowerPoint master (provide this file).
- `outputs/`
  - `pptx/` – generated decks.
  - `insights_logs/` – JSON/CSV insights logs.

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
python -m qbr_agent.main \
  --brand-id BRAND123 \
  --quarter 2024Q4 \
  --input data/BRAND123_2024Q4.csv \
  --output-dir outputs/BRAND123_2024Q4
```

This will:

- Ingest and normalize the input file.
- Retrieve the brand’s historical KPIs.
- Select baseline + high‑impact metrics, perform trend analysis, and generate narratives.
- Assemble a PowerPoint deck from the master template.
- Write:
  - A `.pptx` file under `outputs/pptx/`.
  - A JSON and/or CSV **insights log** under `outputs/insights_logs/`.

### Next steps

- Wire this package into your preferred scheduler (e.g. cron, Airflow, Cloud Scheduler) to run QBR generation for all active brands each quarter.
- Connect ingestion to your real data warehouse / exports by customizing `config/field_mapping.yaml` and the ingestion adapters in `qbr_agent/ingest.py`.

