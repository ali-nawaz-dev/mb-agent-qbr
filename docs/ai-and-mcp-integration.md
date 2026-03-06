# QBR Creator – AI configuration, API keys, and MCP/GPT Store integration

This document explains:

- How the **AI layer** works (where LLMs are used, and when they are not).
- How to configure **API keys** and `.env`.
- How the **MCP server** wraps the pipeline so you can use QBR Creator from GPT Store apps and other MCP clients.

---

## 1. AI layer (where AI is and isn’t used)

The QBR Creator has a **seven-step workflow** (see `docs/workflow-seven-steps.md`). Only **Step 3** uses a reasoning model (LLM).

| Step | Name | Uses AI? |
|------|------|----------|
| 1 | Data ingestion & normalization | No |
| 2 | Data quality checks | Light AI (optional interpretation) |
| 3 | Metric selection & insight generation | **Yes – core AI step** |
| 4 | Historical comparison & trend analysis | AI + engineering |
| 5 | Narrative drafting | AI |
| 6 | PPTX assembly | No |
| 7 | Insights log generation | No |

The **core AI task** is in **Step 3**:

- Input: brand profile, quarter, normalized metrics, trend views, history snapshots.
- Output: 5–7 insights answering “what actually matters this quarter, and why?”
- Implementation: `qbr_agent/reasoning_adapter.py` + `config/ai_config.yaml`.

Everything else (ingestion, schema mapping, trend math, PPTX generation, logs) is deterministic Python code with no AI calls.

---

## 2. AI configuration (`config/ai_config.yaml`)

File: `config/ai_config.yaml`

- `environment`: `dev` | `stage` | `production`
- `reasoning_model`:
  - `dev`: low-cost/free model for local iteration.
  - `stage`: staging model (usually Bedrock).
  - `production`: production Bedrock model.

Example (simplified):

```yaml
environment: dev

reasoning_model:
  dev:
    provider: openai
    model_id: gpt-4o-mini
  stage:
    provider: bedrock
    model_id: anthropic.claude-3-sonnet-v2
  production:
    provider: bedrock
    model_id: anthropic.claude-3-5-sonnet-v2
```

The reasoning adapter reads this config and then:

- Chooses a **provider**: `openai`, `anthropic`, or `bedrock`.
- Chooses a **model_id**.
- Looks for API keys / AWS credentials in the environment.

---

## 3. API keys, `.env`, and dev fallback

### 3.1 Where keys are read from

Keys are **never** stored in config files. They are read from **environment variables**:

- OpenAI: `OPENAI_API_KEY`
- Anthropic: `ANTHROPIC_API_KEY`
- AWS Bedrock: AWS credentials (IAM role or `~/.aws/credentials`); optional `AWS_REGION` or `aws_region` in `ai_config.yaml`.

Both the CLI and the MCP server load a `.env` file from the project root (via `python-dotenv`) so you can put keys there during development.

### 3.2 `.env` file

File: `.env` (in project root; see the checked-in template)

Example:

```bash
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=
# AWS_REGION=us-east-1
```

Notes:

- `.env` is listed in `.gitignore` so you don’t accidentally commit keys.
- When you run:
  - `python -m qbr_agent.main ...` (CLI), or
  - `python -m qbr_agent.mcp_server` (MCP server),
  both load `.env` automatically.

### 3.3 Dev fallback (no key required)

Behavior is controlled by `environment` in `ai_config.yaml` and whether keys are present:

| Environment | Keys set? | Behavior |
|-------------|-----------|----------|
| `dev`, no `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | No | **Dev fallback**: template-based insights built from trend data (no LLM call, no cost). |
| `dev`, key present for chosen provider | Yes | Uses the reasoning model (OpenAI / Anthropic / Bedrock) for metric selection & “why it matters”. |
| `stage` / `production` | Yes (or IAM for Bedrock) | Same as dev-with-key; typically Bedrock in production. |

Dev fallback is implemented in `qbr_agent/reasoning_adapter.py`:

- It looks at `environment` and checks for keys.
- If `environment == "dev"` and **no key is set**, it produces simple, deterministic insights such as:
  > “Revenue increased by 12.0% in 2024Q4 for Brand X.”
- This ensures the **pipeline always runs in dev**, even without any external AI access.

---

## 4. MCP server and tools

The project includes an MCP server that exposes the QBR pipeline as a tool.

### 4.1 MCP server module

File: `qbr_agent/mcp_server.py`

Key points:

- Uses `mcp.server.fastmcp.FastMCP` to implement a stdio MCP server.
- Loads `.env` on import so `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` are available.
- Wraps the existing pipeline (no duplicate logic).

### 4.2 Tool: `run_qbr`

Signature:

```python
run_qbr(
    brand_id: str,
    quarter: str,
    input_path: str,
    output_dir: str = "outputs",
    snapshot_dir: Optional[str] = "outputs/snapshots",
    master_template_path: str = "assets/qbr_master_template.potx",
    history_horizon_quarters: int = 4,
) -> Dict[str, Any]
```

What it does:

- Builds a `GenerationConfig` and calls `run_pipeline(config)`.
- Returns a JSON-serializable dict:

```json
{
  "brand_id": "BRAND123",
  "quarter": "2024Q4",
  "output_dir": "outputs",
  "deck_path": "outputs/pptx/BRAND123_2024Q4_QBR.pptx",
  "insights": {
    "path": "outputs/insights_logs/BRAND123_2024Q4.json",
    "insight_count": 7,
    "preview": [ /* first few insights */ ]
  },
  "snapshot_dir": "outputs/snapshots"
}
```

---

## 5. Running and checking locally

### 5.1 CLI (no MCP)

From the project root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: edit .env to add OPENAI_API_KEY / ANTHROPIC_API_KEY

python -m qbr_agent.main \
  --brand-id BRAND123 \
  --quarter 2024Q4 \
  --input sample_data/BRAND123_2024Q4.csv \
  --output-dir outputs \
  --snapshot-dir outputs/snapshots
```

Check:

- Deck: `outputs/pptx/BRAND123_2024Q4_QBR.pptx`
- Insights log: `outputs/insights_logs/*.json` / `.csv`
- Snapshots: `outputs/snapshots/...`

### 5.2 Dashboard

```bash
streamlit run dashboard/overview.py
```

In the app:

- Section **“3a. AI layer (Step 3) & API keys”** shows:
  - Environment, provider, model.
  - Whether `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` are set.
  - Whether **dev fallback** or a real model was used in the last run.

### 5.3 MCP server (for GPT Store / MCP clients)

Start the MCP server over stdio:

```bash
python -m qbr_agent.mcp_server
```

If it starts without error and waits, the server is ready. Any MCP-compatible client can now connect to this stdio server and call the `run_qbr` tool.

---

## 6. Example MCP manifest snippet

Here’s an example JSON manifest you can adapt for a GPT Store app / connector:

```json
{
  "name": "qbr-creator",
  "version": "1.0.0",
  "display_name": "QBR Creator",
  "description": "Generates QBR decks and insights for a brand and quarter using the QBR Creator pipeline.",
  "license": "Proprietary",
  "mcp": {
    "transport": {
      "stdio": {
        "command": ".venv/bin/python",
        "args": [
          "-m",
          "qbr_agent.mcp_server"
        ]
      }
    }
  },
  "tools": [
    {
      "name": "run_qbr",
      "description": "Run the seven-step QBR workflow for a brand and quarter, returning deck and insights metadata.",
      "input_schema": {
        "type": "object",
        "required": ["brand_id", "quarter", "input_path"],
        "properties": {
          "brand_id": {
            "type": "string",
            "description": "Brand identifier, e.g. BRAND123."
          },
          "quarter": {
            "type": "string",
            "description": "Quarter label, e.g. 2024Q4."
          },
          "input_path": {
            "type": "string",
            "description": "Path (from server working directory) to the quarterly data file for this brand."
          },
          "output_dir": {
            "type": "string",
            "description": "Base output directory for decks and logs.",
            "default": "outputs"
          },
          "snapshot_dir": {
            "type": "string",
            "description": "Directory for KPI snapshots (for QoQ trends).",
            "default": "outputs/snapshots"
          },
          "master_template_path": {
            "type": "string",
            "description": "Path to the MB-approved PPT master template.",
            "default": "assets/qbr_master_template.potx"
          },
          "history_horizon_quarters": {
            "type": "integer",
            "description": "Number of prior quarters to load from snapshot store.",
            "default": 4
          }
        }
      }
    }
  ]
}
```

Adjust `"command"` / `"args"` based on how you launch Python in your environment.

---

## 7. Where to look for more detail

- **AI vs non-AI steps:** `docs/workflow-seven-steps.md`
- **Core AI task and layers:** `docs/core-ai-task-and-layers.md`
- **Rule-based vs AI layer and cost:** `docs/rule-based-vs-ai-layer.md`
- **Architecture and diagrams:** `docs/architecture-diagrams.md`
- **Config:**
  - `config/ai_config.yaml` – environment and reasoning model config.
  - `.env` – local API keys (not committed).

