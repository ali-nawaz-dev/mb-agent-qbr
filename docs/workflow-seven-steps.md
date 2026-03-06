# QBR Creator: Workflow (INPUT → Process Steps 1–7 → OUTPUT)

This document defines the canonical workflow for rebuilding the QBR Creator. Each step has a clear task type (no AI, light AI, or AI) and technical notes.

---

## INPUT (no AI needed)

All inputs are consumed by deterministic or config-driven logic. No AI is used to read or interpret inputs.

| Input | Description |
|-------|-------------|
| **Quarterly performance data export** | CSV, JSON, or Excel for a brand: KPIs, time series, dimensions. |
| **Historical QBR decks or KPI snapshots** | Prior quarters’ decks or stored KPI snapshots for the brand. |
| **PowerPoint design master** | Fonts, colors, layouts, chart styles (.potx/.pptx). |
| **Standard QBR outline** | Slide order, required sections (e.g. `qbr_outline.yaml`). |
| **Brand metadata** | Brand name, category, tier, account manager. |

---

## PROCESS

### Step 1 — Data Ingestion & Normalization (no AI)

- **Activities:** Field mapping, schema normalization, deduplication, type casting.
- **Task type:** Pure engineering.
- **Goal:** Deterministic rules map raw export fields to a standard internal schema.
- **Technical note:** Config-driven (e.g. `field_mapping.yaml`); no model calls.

---

### Step 2 — Data Quality Checks (light AI)

- **Activities:** Statistical methods catch missing values and threshold anomalies. **AI layer interprets what it means** — e.g. is a 40% GMV drop seasonality or a real signal? Generates a plain-language flag for each issue found.
- **Task type:** Engineering with light AI use.
- **Technical note:** Engineering does the detection; AI interprets and produces human-readable flags.

---

### Step 3 — Metric Selection & Insight Generation (AI — core task)

- **Activities:** LLM reasons over the normalized data to select the **5–7 most impactful metrics** for that specific brand, filters low-signal noise, and produces short explanations for **why each metric matters** in this brand’s context. This is where the most meaningful AI work happens.
- **Task type:** AI (core task).
- **Technical notes:**
  - **Configurable reasoning model** — must support selecting which reasoning model to use.
  - **AWS compatibility** — must work using AWS (e.g. Bedrock, or API gateway to external model).
  - **Environment switch** — At development level, option to use a free alternative; ability to switch **Dev / Stage / Production** (e.g. different model or endpoint per environment).
- **API keys and dev fallback:**
  - **Dev, no API key:** Pipeline runs without calling an LLM. A template fallback in the reasoning adapter produces simple insights from trend data (e.g. “Metric X increased by Y% in quarter Z”). No `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` required.
  - **Dev / Stage / Production with real AI:** Set `OPENAI_API_KEY` (OpenAI), `ANTHROPIC_API_KEY` (Anthropic), or use AWS Bedrock (IAM). Config: `config/ai_config.yaml` (environment, provider, model_id).

---

### Step 4 — Historical Comparison & Trend Analysis (AI + engineering)

- **Activities:**
  - **Engineering:** Pull prior KPI snapshots and calculate QoQ/MoM deltas mechanically.
  - **AI layer:** Interprets the trends; writes callouts for **spikes**, **drops**, **emerging patterns**; maintains narrative continuity with prior quarters; flags any definition changes across periods.
- **Task type:** AI + engineering.
- **Technical note:** Math and series computation are deterministic; interpretation and callout text are AI.

---

### Step 5 — Narrative Drafting (AI)

- **Activities:** LLM converts structured insights into polished business prose: **executive summary**, **slide-level commentary**, **contextual callouts**. Tone and structure follow the QBR outline template.
- **Task type:** AI.
- **Technical note:** Input = structured insights from Steps 3–4; output = final narrative text for deck and log.

---

### Step 6 — PPTX Assembly (no AI)

- **Activities:** Library (e.g. python-pptx) deterministically slots charts, tables, and written narrative into the design master. Layout enforcement, chart rendering, spacing are pure template logic.
- **Task type:** Pure engineering.
- **Technical note:** No AI involved.

---

### Step 7 — Insights Log Generation (no AI)

- **Activities:** Structured JSON/CSV export is assembled mechanically from the outputs of Steps 3–5 — insight text, supporting datapoints, confidence/signal notes, and slide placement are already structured at that point.
- **Task type:** Pure engineering.
- **Technical note:** Logging is key; log must be auditable and usable downstream.

---

## OUTPUT

### Primary output (no AI)

- A fully formatted **.pptx deck** per brand, ready to send externally — charts, tables, written insights, and executive summary, conforming to the design master.

### Secondary output (no AI)

- **Structured insights log** (JSON or CSV) listing each insight, its supporting datapoints, confidence/signal notes, and slide placement — for auditability and downstream use.

---

## Summary: AI vs no-AI by step

| Step | Name | Task type |
|------|------|------------|
| 1 | Data ingestion & normalization | No AI |
| 2 | Data quality checks | Light AI |
| 3 | Metric selection & insight generation | **AI (core)** |
| 4 | Historical comparison & trend analysis | AI + engineering |
| 5 | Narrative drafting | AI |
| 6 | PPTX assembly | No AI |
| 7 | Insights log generation | No AI |

---

## Reasoning model configurability (Step 3 and related AI steps)

- **Configurable reasoning model** — Selection of which model/endpoint to use (e.g. Claude, GPT-4, or Bedrock model).
- **AWS** — Production path must work using AWS (e.g. Bedrock, or private VPC endpoint to model API).
- **Environment switch** — Dev / Stage / Production:
  - **Dev:** Option to use a free or low-cost alternative (e.g. local model, or free-tier API) for iteration.
  - **Stage:** Staging model/endpoint for pre-production validation.
  - **Production:** Production reasoning model on AWS.
