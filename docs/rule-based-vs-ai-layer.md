# QBR Creator: Rule-Based Pipeline vs AI Layer

This document compares the rule-based pipeline with an optional AI (LLM) layer, outlines advantages of each, and explains cost and integration implications so you can decide where (and whether) to use AI.

---

## 1. Overview

The QBR Creator can run in two ways:

- **Rule-based pipeline (current):** Fixed logic, config-driven metrics, template narratives. No external AI API. No per-request AI cost.
- **Hybrid (pipeline + AI layer):** Same pipeline with one optional layer that calls an LLM API to generate narrative text (and optionally metric prioritization). Every call to that layer incurs real API cost.

The rest of the system (ingest, normalization, trends, deck assembly, insights log) is unchanged and remains deterministic.

---

## 2. Rule-Based Pipeline vs AI-Based Layer

| Dimension | Rule-based pipeline | AI-based (LLM) layer |
|-----------|---------------------|----------------------|
| **What it does** | Fixed logic: thresholds (e.g. change > 5%), templates ("X increased by Y%…"), config-driven selection (baseline KPIs, segment). | Model generates text from context: "why this matters for this brand," tone, emphasis. |
| **Cost** | No per-request API cost. Only infra (compute, storage). | Every narrative call = paid API usage (tokens). At 1.3k brands × N calls/quarter, cost scales with volume. |
| **Predictability** | Same inputs → same outputs. Fully auditable, testable. | Outputs vary; need guardrails, retries, fallbacks. |
| **Quality of language** | Correct but generic; same phrasing patterns. | Can be more natural, brand-specific, and varied. |
| **Maintenance** | Change rules/config; no model or prompt drift. | Prompts and model choice need tuning; API changes can affect you. |

---

## 3. Advantages of Rule-Based Only

- **Zero LLM cost** – No per-request spend; only your own infra.
- **Predictable spend** – Easier budgeting and no surprise API bills.
- **Stable, auditable output** – Same logic every time; easy to explain and debug.
- **No API dependency** – Works offline; no rate limits or provider outages.
- **Simpler ops** – No API keys, no prompt versioning, no model upgrades.
- **Compliance** – Easier to prove "no external AI" if that's a requirement.

**Best for:** Consistent, template-style narrative; no need for "sounds like a human wrote it" or deep "why it matters" variation per brand.

---

## 4. Advantages of Adding an AI Layer

- **Richer narrative** – "Why this matters" can be tailored to brand/segment/quarter instead of one template.
- **Less repetitive** – Wording can vary so decks don't all sound the same.
- **Executive-ready tone** – LLMs can match a style guide (concise, red/green, no jargon) better than fixed templates.
- **Easier to improve copy** – Change prompt/style guide instead of many code branches.
- **Optional "intelligence"** – e.g. which metrics to emphasize this quarter (if you add that use case).

**Cost:** Every run that hits the LLM costs money (tokens × price). At scale (e.g. 1.3k brands), that's a real line item for the client.

---

## 5. Where AI Fits in the Architecture

The AI layer is a **single, well-defined place** in the pipeline:

- **Position:** Between analytics (trends, callouts) and composition (DeckModel). Inputs: brand, segment, selected metrics, trend summaries, outline section. Outputs: narrative text (and optionally "which metrics to emphasize").
- **Integration:** One abstraction (e.g. `NarrativeGenerator` or `LLMAdapter`): context in → text out. The worker calls it; it optionally calls an external LLM API. No direct access to DW/S3 from the AI layer.
- **Rest of system:** Ingest, normalization, trends, deck assembly, insights log, and persistence remain rule-based and do not call any AI API.

So: **one narrow AI layer** for language (and optional prioritization). Everything else stays deterministic.

---

## 6. Is AI Worth the Cost?

- **Rule-based is enough when:**
  - Stakeholders accept template-style, consistent language.
  - You don't need per-brand or per-quarter variation in "why it matters."
  - Budget or policy favors no external AI / no variable API cost.

- **AI is worth considering when:**
  - "Sounds like a human / tailored to this brand" is a stated requirement.
  - You want one place (prompts) to improve copy without changing code.
  - You're willing to pay per run and to manage API keys, limits, and fallbacks.

**Summary:** Rule-based = no AI cost and full control. AI = better, more flexible language at a real per-request cost to the client.

---

## 7. Current implementation: API keys and dev fallback

The codebase implements a **single AI layer** at Step 3 (metric selection and insight generation) via `qbr_agent/reasoning_adapter.py`, configured by `config/ai_config.yaml`.

| Environment | API key | Behavior |
|-------------|---------|----------|
| **dev**, no `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` | Not required | **Dev fallback:** Template-based insights are generated from trend data (e.g. “Metric X increased by Y% in quarter Z”). No LLM call; pipeline completes with zero API cost. |
| **dev**, with key set | Required for chosen provider | Reasoning model (OpenAI, Anthropic, or Bedrock) is called; real metric selection and narrative. |
| **stage** / **production** | Required (or AWS IAM for Bedrock) | Same as dev-with-key; typically Bedrock in production. |

**Environment variables:** `OPENAI_API_KEY` (OpenAI), `ANTHROPIC_API_KEY` (Anthropic). For Bedrock, AWS credentials (IAM role or `~/.aws/credentials`); no API key in env.

So: **no API key is needed to run the pipeline in dev** — you get template-style insights. Set keys (or use Bedrock) when you want real AI-generated selection and “why it matters” text.

---

## 8. Reducing Cost When You Integrate AI

If you add an AI layer, you can limit how much "every request" costs:

| Approach | Description |
|----------|-------------|
| **Use AI only where it matters** | e.g. Only "executive summary" + "why it matters" bullets; keep the rest (titles, labels, table text) rule-based. Fewer calls = lower cost. |
| **Batch / reduce calls** | One structured call per brand (e.g. "return 5 insight texts + 1 exec summary") instead of many small calls. Fewer round-trips and often fewer total tokens. |
| **Cheaper models** | Use a smaller/cheaper model for simple narrative; reserve premium models for exec summary or complex cases. |
| **Fallback to rules** | If API fails or budget is exceeded, fall back to the rule-based narrative. You still ship; cost is capped. |
| **Cache** | If the same (brand, quarter, metrics) is requested again, serve cached narrative instead of calling the API (only where that's acceptable). |
| **Opt-in or tier** | "Standard" = rule-based (no AI cost); "Premium" or "AI-enhanced" = with LLM, and only charge or run AI for those. |

---

## 9. Recommendation Summary

- **Architecture:** Keep a clear separation: deterministic pipeline + optional **single AI layer** for narrative (and optionally metric prioritization).
- **Cost:** Rule-based = no per-request AI cost. AI = real money per request; control it with batching, fallback, caching, and tiers.
- **Decision:** Use rule-based when cost and predictability matter most; add the AI layer when language quality and variation justify the cost, and design so the client's spend is controllable and transparent.
