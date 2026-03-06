# QBR Creator – Dashboard Requirements

This document defines the **overview dashboard** that gives visibility into each aspect of the QBR Creator requirements: template governance, ingestion/normalization, metric selection, historical snapshots and trend views, deck generation, insights log, and execution/jobs.

---

## 1. Template governance (design + narrative)

**Requirement**: Maintain a PowerPoint design master and standard QBR outline; enforce brand-safe formatting.

**Dashboard section: Template governance**

| Element | Description |
|--------|--------------|
| **Master template** | Status: present / missing; path; last modified. If missing, show warning. |
| **Outline** | Loaded sections from `qbr_outline.yaml`: section name, order, slide count. |
| **Layout keys** | List of layout keys referenced in the outline (e.g. TITLE_AND_CONTENT, TWO_CONTENT). |
| **Validation** | Last style-validation result (if implemented): pass / fail; link to report. |

**Data source**: File system (template path, outline YAML); optional validation job output.

---

## 2. Ingest + normalize quarterly data

**Requirement**: Accept large data files, map/normalize to a consistent schema.

**Dashboard section: Data ingestion & normalization**

| Element | Description |
|--------|--------------|
| **Last run** | Timestamp, brand_id, quarter, input file/source. |
| **Records ingested** | Count of KPIRecords after normalization. |
| **Schema mapping** | Active field mapping (from `field_mapping.yaml`): canonical field → source. |
| **Data quality** | Summary: number of issues by severity (high / medium / low); list of issue types (missing columns, invalid period, invalid value). |
| **Sample rows** | Optional: first N normalized rows (brand_id, period_label, metric_id, value). |

**Data source**: Run metadata (from job or CLI); `config/field_mapping.yaml`; data quality list from last ingest.

---

## 3. Metric selection (brand-aware intelligence)

**Requirement**: Identify required datapoints, select impactful insights, filter noisy metrics, flag data quality; produce “why these metrics matter” explanations.

**Dashboard section: Metric selection & insights**

| Element | Description |
|--------|--------------|
| **Baseline KPIs** | Loaded baseline metrics per segment (from `baseline_kpis.yaml`): metric_id, name, priority. |
| **Selected metrics** | Metrics that made it into this run’s deck/insights (with trend data). |
| **Excluded / low-signal** | Optional: count or list of metrics excluded (e.g. stable, low change). |
| **Insights count** | Number of insights generated (trend, anomaly, milestone, etc.). |
| **Sample insights** | Top 5–10 insights: metric, type, summary text, slide/section. |

**Data source**: Config (`baseline_kpis.yaml`); last run’s insights list and trend_views.

---

## 4. Historical comparison + trend analysis

**Requirement**: Retrieve prior QBRs / stored historical KPI snapshots; generate trend views and narrative callouts (QoQ, MoM, spikes/drops, emerging patterns); keep continuity and call out definition changes.

**Dashboard section: Historical snapshots & trend views**

| Element | Description |
|--------|--------------|
| **Snapshot store** | Path or endpoint; whether snapshots are enabled for this run. |
| **Prior quarters available** | Per brand (or selected brand): list of quarters with stored snapshots. |
| **Trend views** | For last run: per-metric trend view summary: metric_id, QoQ change, number of callouts (spike/drop/new_high/new_low/definition_change). |
| **Callouts** | Table or list: metric, period, callout_type, short_text. |
| **Definition changes** | Metrics flagged with definition_change in this run (if any). |

**Data source**: Snapshot store (list_quarters_available, load_snapshot); last run’s `trend_views` in insights JSON.

---

## 5. Deck generation (PowerPoint output)

**Requirement**: Produce final .pptx matching design requirements; include charts, tables, written insights, executive summary.

**Dashboard section: Deck generation**

| Element | Description |
|--------|--------------|
| **Last run output** | Brand, quarter; path or URL to generated .pptx. |
| **Deck structure** | Section count; slide count per section; list of slide titles. |
| **Visuals** | Per slide: count of charts, tables, text blocks. |
| **Executive summary** | Count of insights in exec summary; optional preview text. |

**Data source**: Run metadata (output path/URL); optional parse of DeckModel or run log.

---

## 6. Insights log (auditability)

**Requirement**: Output structured insights log (JSON/CSV) with each insight, supporting datapoints, slide placement.

**Dashboard section: Insights log**

| Element | Description |
|--------|--------------|
| **Last run outputs** | Paths or URLs to `*_insights.json` and `*_insights.csv`. |
| **Schema** | Link to or summary of `insights_log_schema.json`. |
| **Record counts** | Number of insights in JSON; number of rows in CSV. |
| **Trend views in log** | Whether trend_views are included in JSON; count. |

**Data source**: Run metadata; optional read of last JSON (counts, keys).

---

## 7. Execution & jobs (orchestration)

**Requirement**: On-demand and batch execution; traceability of runs.

**Dashboard section: Execution overview**

| Element | Description |
|--------|--------------|
| **Recent jobs** | Table: job_id, brand_id, quarter, status, started_at, finished_at, deck_url, error_message. |
| **Batch runs** | If applicable: last batch run id, quarters, total jobs, succeeded/failed counts. |
| **Queue depth** | If using SQS: approximate number of messages (optional). |

**Data source**: Metadata DB (`qbr_jobs`); optional SQS API.

---

## Implementation notes

- **Local / dev**: Dashboard can read from local `outputs/` (e.g. last run’s insights JSON, snapshot dir, config files) and show mock or single-run data.
- **Production**: Dashboard backend (e.g. FastAPI or Lambda) reads from S3, RDS/DynamoDB, and config store; frontend (Streamlit, React, or internal BI) consumes APIs.
- **Miro/Lucid**: Use the sections above as swimlanes or panels in a “QBR Creator – Operations dashboard” diagram.
