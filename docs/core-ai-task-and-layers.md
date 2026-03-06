# QBR Creator: Core AI Task and Three Layers

This document defines the three-layer architecture: **Input** (brand data), **Core AI** (metric selection and insight generation via a reasoning model), and **Output** (PowerPoint generation, no AI). Rule-based logic for metric selection and insight generation is removed; the core AI task is performed only by a reasoning model (LLM).

---

## 1. Three Layers Overview

| Layer | Role | Uses AI? | Description |
|-------|------|----------|-------------|
| **Input** | Brand data | No | Source of truth for one brand: quarterly data, history. At the moment: **select from folder** (e.g. data file or folder per brand). |
| **Core AI** | Metric selection + insight generation | **Yes** | Reasoning model receives brand data profile + history and answers: *What are the 5–7 things that actually matter, and why?* Output: selected insights with narrative. |
| **Output** | Format / delivery | No | PowerPoint generation from template. Purely deterministic (python-pptx, master template, DeckModel). |

---

## 2. Data Inputs (no AI needed)

All of the following are **inputs to the pipeline**. None require AI; they are ingested, loaded, or applied by deterministic logic (config, file read, validation).

| Input | Description |
|-------|--------------|
| **Quarterly performance data export** | CSV, JSON, or Excel for one brand: KPIs, time series, dimensions (e.g. channel, region). Source: file or folder per brand. |
| **Historical QBR decks or KPI snapshots** | Prior quarters’ decks or stored KPI snapshots for the brand. Used for trend context and continuity; loaded from snapshot store or folder. |
| **PowerPoint design master** | MB-approved .potx/.pptx: fonts, colors, layouts, chart styles. Applied in the output layer; no AI. |
| **Standard QBR outline** | Slide order, required sections, slide types (e.g. `qbr_outline.yaml`). Drives deck structure; no AI. |
| **Brand metadata** | Brand name, category, tier, account manager. Enriches context for the core AI layer and for deck titling; supplied via config or data file. |

---

## 3. Input Layer — Brand Data

- **Purpose:** Supply the agent with one brand’s data profile and, when available, historical context.
- **Content:** The data inputs above (quarterly export, history/snapshots, outline, master, brand metadata) are combined into a normalized view: KPIs, trend series, brand metadata.
- **Source (current):** **Select from folder.** The run is given a path to a folder or file containing that brand’s data (e.g. CSV/JSON/Excel for the quarter). Historical data can come from the same folder (prior quarter files) or from a snapshot store.
- **No AI:** Ingestion, normalization, and data-quality checks are deterministic (mapping, validation, DQ rules).

---

## 4. Core AI Task — Metric Selection and Insight Generation

This is the **only** part of the pipeline that uses a model. Rule-based selection and rule-based narrative have been removed.

### 4.1 Why a reasoning model (LLM)

- We give the model **one brand’s data profile and history** and ask: **What are the 5–7 things that actually matter, and why?**
- That question is **interpretive and contextual**: it depends on the brand, the quarter, and what’s notable in the data. A rule-based system would always apply the same thresholds and templates, so **output would be the same across brands** (or only trivially different). To get **brand- and quarter-specific** selection and explanation, we need a **reasoning model**.
- The model’s job is to:
  1. **Select** the 5–7 most relevant metrics or findings for this brand and quarter.
  2. **Explain** for each: why it matters (short, executive-ready narrative).

So: **metric selection and insight generation are the core AI task** and must be done by a reasoning model (LLM), not by fixed rules.

### 4.2 Contract (reasoning adapter)

- **Input to the model (structured):**
  - Brand id, name, segment.
  - Quarter and period context.
  - Data profile: available metrics, current values, QoQ/MoM and trend summary (e.g. from trend_views).
  - Optional: prior quarters’ snapshots or prior QBR insight summaries for continuity.

- **Output from the model:**
  - A list of **5–7 insights**, each with:
    - Metric (or finding) identifier and name.
    - Short narrative: *why this matters* for this brand/quarter.
    - Optional: insight type (e.g. trend, anomaly, milestone), supporting values reference.

- **Implementation:** A **reasoning adapter** (`qbr_agent/reasoning_adapter.py`) calls the chosen LLM with this input and parses the response into the pipeline’s `Insight` type. Configured via `config/ai_config.yaml` (environment, provider, model_id).
- **Dev fallback:** When `environment: dev` and neither `OPENAI_API_KEY` nor `ANTHROPIC_API_KEY` is set, the adapter uses a **template fallback**: it builds simple insights from trend data (e.g. “Metric X increased by Y% in quarter Z”) so the pipeline runs without any LLM call or API key. For real AI output, set the appropriate API key or use AWS Bedrock (IAM).

---

## 5. Output Layer — PowerPoint Generation

- **Purpose:** Turn the selected insights and any supporting data (tables, charts) into the final QBR deck.
- **Process:** Build a `DeckModel` from the outline (sections, slides) and the insights + trend data; render slides using the MB-approved master template (python-pptx).
- **No AI:** Layout, formatting, charts, and text placement are fully deterministic. The only “content” that came from AI is the narrative text and the choice of what to show (produced by the core AI layer).

---

## 6. Data Flow Summary

```
[Input layer]
  Brand data (folder / file) → Ingest & normalize → KPIs, trend_views, history summary
        ↓
[Core AI layer]
  Brand profile + trend summary + history → Reasoning model (LLM)
        → "What are the 5–7 things that matter, and why?"
        → List[Insight] (metric selection + narrative)
        ↓
[Output layer]
  Insights + DeckModel structure → PowerPoint generation (template, no AI) → .pptx + insights log
```

---

## 7. Rationale: No rule-based metric selection or insight generation

- **Rule-based** would always apply the same criteria (e.g. “all metrics with change > 5%”) and the same template sentences. Output would be **the same across brands** apart from numbers.
- The requirement is **brand- and quarter-specific** answers to “what matters and why.” That needs **reasoning** over the data and context, hence a **reasoning model (LLM)**.
- Therefore rule-based logic for **metric selection** and **insight generation** is removed; the agent uses the reasoning model at that layer. Input and output layers remain non-AI.
