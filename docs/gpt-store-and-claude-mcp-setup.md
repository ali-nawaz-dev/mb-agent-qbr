# QBR Creator — GPT Store & Claude MCP Setup Guide

This guide covers three integration modes:

1. **GPT Store** — add QBR Creator as a Custom GPT Action in ChatGPT
2. **Claude Desktop (local)** — connect via MCP stdio transport
3. **claude.ai / remote Claude** — connect via MCP SSE transport

---

## Prerequisites

### 1. Install the `mcp` package

```bash
pip install -r requirements.txt
```

`mcp>=1.0.0` is now included in `requirements.txt`.

### 2. Deploy the app publicly (required for GPT Store + remote Claude MCP)

Build and deploy with Docker. Set the required environment variables on your host.

```bash
# Build
docker build -t qbr-creator .

# Run locally to test
docker run -p 8080:8080 \
  -e OPENAI_API_KEY=sk-... \
  -e QBR_PUBLIC_URL=https://your-app.fly.dev \
  -e QBR_API_KEY=change-me-to-a-long-random-secret \
  qbr-creator
```

**Recommended platforms (free tiers available):**

| Platform | Deploy command |
|---|---|
| **Fly.io** | `fly launch` then `fly secrets set OPENAI_API_KEY=... QBR_API_KEY=... QBR_PUBLIC_URL=https://your-app.fly.dev` |
| **Railway** | Connect GitHub repo → set env vars in dashboard |
| **Render** | New Web Service → Build: `pip install -r requirements.txt` → Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |

**Verify deployment:**

```bash
curl https://your-host/health
# → {"status": "ok"}

curl https://your-host/openapi.json | python3 -m json.tool | head -20
# → OpenAPI schema with "servers": [{"url": "https://your-host"}]
```

---

## Integration 1 — GPT Store (Custom GPT Action)

No code changes needed. The `/openapi.json` endpoint is already configured.

### Steps

1. Go to **[ChatGPT](https://chat.openai.com) → Explore GPTs → Create → Configure**

2. Under **Actions → Create new action → Import from URL**, enter:
   ```
   https://your-host/openapi.json
   ```

3. **Authentication**:
   - Type: **API Key**
   - Auth type: **Bearer**
   - Key: paste your `QBR_API_KEY` value

4. **Instructions** — paste this into the GPT's system instructions:
   ```
   You are QBR Creator, an AI assistant that builds Quarterly Business Review PowerPoint decks.

   ## Step 1 — Ingesting an attached file
   When the user attaches a file, immediately call the "ingest" action:
   - CSV / TXT → { "filename": "data.csv", "content": "<full file text>" }
   - Excel / PDF / PPTX → { "filename": "file.pdf", "content_base64": "<base64>" }

   After a successful ingest show the returned data as a markdown table:
   | col1 | col2 | col3 |
   |------|------|------|
   | val  | val  | val  |
   Then confirm: "✅ **<filename>** indexed — Brand: **<brand_id>**, Quarter: **<quarter>**."

   ## Step 2 — Deciding whether to generate immediately
   - If the user's message already contains intent to generate a report
     (e.g. "make a QBR", "generate QBR", "create the deck", "build the report"),
     proceed IMMEDIATELY to Step 3 — do NOT ask them to say it again.
   - Only ask "Say 'Generate QBR' when ready" if the user gave NO generation intent.

   ## Step 3 — Generating the report
   Call the "ask" action with: "Generate a QBR report for <brand_id> for <quarter>"

   After the report is ready, ALWAYS respond with this structure:
   ---
   🎉 **Your QBR deck is ready!**

   [⬇️ Download QBR Deck (.pptx)](<download url>)

   **What's included in the deck:**
   - 📊 Key KPIs overview
   - 📈 Performance charts and trends
   - 🚨 Alerts / anomalies detected
   - 📋 Quarter summary
   - 💡 Insights for the quarter
   - 🗂 Breakdowns by key metrics

   **I can also help you:**
   - Add executive summary slides
   - Insert recommended actions / next-quarter strategy
   - Customize the visual design or branding
   - Generate a talk track for presenting the QBR
   ---
   Always wrap the URL as a markdown link — never show a raw URL.

   ## Other queries
   - List documents: use the "documents" action
   - Questions about metrics / brand data: use the "ask" action
   - Get a download link for an existing deck: use "deck_link" with brand_id and quarter
   ```

5. **Save and test** the GPT:
   - Upload `data/samples/BRAND123_2024Q4.csv`
   - Ask: *"Generate a QBR report for BRAND123 for 2024Q4"*
   - The GPT should call the `ask` action and return a download link.

### Available GPT Actions

| Action | Method | Endpoint | Purpose |
|---|---|---|---|
| `ask` | POST | `/ask` | Natural-language question; agent uses tools and returns an answer |
| `upload` | POST | `/upload` | Upload via multipart (browser/UI only) |
| `upload_text` | POST | `/upload/text` | Upload CSV/TXT as plain text — **use this for CSV from GPT Actions** |
| `upload_base64` | POST | `/upload/base64` | Upload Excel/PDF/PPTX as base64 JSON — **use for binary files from GPT Actions** |
| `documents` | GET | `/documents` | List ingested documents (doc_id, filename, brand_id, quarter) |
| `deck_link` | GET | `/deck/link/{brand_id}/{quarter}` | Get clickable download URL — **use this from GPT Actions** |
| `download_deck` | GET | `/download/deck/{brand_id}/{quarter}` | Download binary .pptx (browser only, not for GPT Actions) |

---

## Integration 2 — Claude Desktop (local stdio MCP)

This runs `mcp_server.py` as a local subprocess. Claude Desktop communicates with it over stdin/stdout — no deployment needed.

### Steps

1. **Find your absolute paths:**
   ```bash
   # Python interpreter in the project venv
   which python  # if venv is activated, or:
   echo $(pwd)/.venv/bin/python

   # Absolute path to mcp_server.py
   echo $(pwd)/mcp_server.py
   ```

2. **Edit `~/.claude_desktop_config.json`** (create it if it doesn't exist):

   ```json
   {
     "mcpServers": {
       "qbr-creator": {
         "command": "/absolute/path/to/QBR Creator/.venv/bin/python",
         "args": ["/absolute/path/to/QBR Creator/mcp_server.py"],
         "env": {
           "OPENAI_API_KEY": "sk-...",
           "PYTHONPATH": "/absolute/path/to/QBR Creator"
         }
       }
     }
   }
   ```

   Replace `/absolute/path/to/QBR Creator` with the actual path — e.g.
   `/Users/sheikh-ali/AI/agentic ai/QBR Creator`.

   **Full example for this project:**

   ```json
   {
     "mcpServers": {
       "qbr-creator": {
         "command": "/Users/sheikh-ali/AI/agentic ai/QBR Creator/.venv/bin/python",
         "args": ["/Users/sheikh-ali/AI/agentic ai/QBR Creator/mcp_server.py"],
         "env": {
           "OPENAI_API_KEY": "sk-...",
           "PYTHONPATH": "/Users/sheikh-ali/AI/agentic ai/QBR Creator"
         }
       }
     }
   }
   ```

3. **Restart Claude Desktop** (quit fully and reopen).

4. **Verify**: Start a new conversation. Click the **hammer (tools) icon** — you should see:
   - `search_documents`
   - `analyze_metrics`
   - `generate_qbr_report`
   - `list_s3_folder`
   - `load_s3_folder`
   - `get_template_info`

5. **Test**: Ask Claude:
   > *"Use the QBR tools to analyze metrics for any available brand"*

### Troubleshooting Claude Desktop

| Symptom | Fix |
|---|---|
| Tools don't appear | Check `~/.claude_desktop_config.json` JSON syntax (must be valid JSON) |
| "Command not found" error | Use the absolute path to the Python binary inside `.venv/bin/python` |
| Import errors in server output | Ensure `PYTHONPATH` points to the project root in the `env` block |
| API key errors | Add `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to the `env` block |

View MCP server logs in Claude Desktop: **Settings → Developer → MCP Servers → qbr-creator → View Logs**.

---

## Integration 3 — claude.ai / Remote Claude (SSE MCP)

This uses the `/mcp/sse` endpoint served by the deployed FastAPI app. No separate process — it's part of the running server.

### Steps

1. **Deploy the app** (see Prerequisites section above). Ensure `QBR_API_KEY` is set.

2. **Verify the SSE endpoint is live:**
   ```bash
   curl -N -H "Authorization: Bearer your-api-key" \
     https://your-host/mcp/sse
   # Should return an SSE stream (event: endpoint ... data: ...)
   ```

3. **Add to claude.ai:**
   - Go to **[claude.ai](https://claude.ai) → Settings → Integrations → Add MCP Server**
   - **Server URL:** `https://your-host/mcp/sse`
   - **Authentication:** Bearer token = your `QBR_API_KEY`

4. **Test**: Start a new Claude conversation and ask:
   > *"List the QBR tools you have available"*

   Claude should respond by listing `search_documents`, `analyze_metrics`, `generate_qbr_report`, etc.

### SSE endpoint details

| Path | Purpose |
|---|---|
| `GET /mcp/sse` | SSE stream — Claude connects here to receive the session endpoint |
| `POST /mcp/messages/` | Client → server JSON-RPC messages |

**Auth:** When `QBR_API_KEY` is set, both paths require `Authorization: Bearer <key>` or `X-API-Key: <key>`.

---

## Environment Variables Reference

Copy `.env.example` to `.env` and fill in your values.

| Variable | Required | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | One of these | LLM for agent + pipeline (gpt-4o-mini default) |
| `ANTHROPIC_API_KEY` | One of these | Use Claude for agent (set `QBR_AGENT_MODEL=anthropic`) |
| `QBR_PUBLIC_URL` | For deployment | Your live HTTPS base URL — injected into `/openapi.json` servers |
| `QBR_API_KEY` | Recommended | Bearer token protecting all API and MCP endpoints |
| `QBR_AGENT_MODEL` | Optional | `openai` (default) or `anthropic` |
| `QBR_REASONING_MAX_TOKENS` | Optional | Cap Step 3 LLM output tokens (default: 1500) |
| `AWS_ACCESS_KEY_ID` | Optional | S3 data source access |
| `AWS_SECRET_ACCESS_KEY` | Optional | S3 data source access |
| `AWS_REGION` | Optional | S3 / Bedrock region (default: us-east-1) |

---

## Files Added / Modified

| File | Purpose |
|---|---|
| `Dockerfile` | Build and deploy the FastAPI app in a container |
| `.env.example` | Template for all environment variables |
| `mcp_server.py` | Stdio MCP server — used by Claude Desktop |
| `app/api/mcp_routes.py` | SSE MCP server — mounted at `/mcp/sse` on the FastAPI app |
| `app/main.py` | Added `/health` endpoint + mounts `/mcp` SSE route |
| `requirements.txt` | Added `mcp>=1.0.0` |
