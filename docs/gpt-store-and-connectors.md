# Using QBR Creator with GPT Store and Connectors

You can use the QBR AI Agent as a **Custom GPT Action** (GPT Store) or from any **HTTP connector** (Zapier, n8n, Make, or custom apps) by hosting the FastAPI app and exposing its OpenAPI schema.

---

## 1. Host your QBR API

The agent is a standard FastAPI app. Deploy it anywhere that can run Python and expose HTTPS:

| Platform | Notes |
|----------|--------|
| **Railway** | Add a `Dockerfile` or use Nixpacks; set `OPENAI_API_KEY`, optional `QBR_API_KEY`, `QBR_PUBLIC_URL`. |
| **Fly.io** | `fly launch`, set secrets for keys and `QBR_PUBLIC_URL=https://your-app.fly.dev`. |
| **Render** | Web Service, build command `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. |
| **Google Cloud Run / AWS Lambda** | Wrap the app with ASGI adapter; set env vars. |
| **Your own server** | Run behind nginx/caddy with HTTPS; use `QBR_PUBLIC_URL=https://your-domain.com`. |

**Required env (on the host):**

- `OPENAI_API_KEY` (or `ANTHROPIC_API_KEY`) so the agent can answer and generate reports.
- `QBR_PUBLIC_URL` = your public base URL (e.g. `https://qbr-agent.fly.dev`). This is written into the OpenAPI `servers` so GPT and connectors know where to call.

**Optional (recommended for production):**

- `QBR_API_KEY` = a secret key. When set, all authenticated endpoints require `Authorization: Bearer <QBR_API_KEY>` or `X-API-Key: <QBR_API_KEY>`. Use this for GPT Store and connectors so only you (or your GPT) can call the API.

---

## 2. GPT Store – Add as a Custom GPT Action

1. **Create or edit a GPT** (ChatGPT → Explore GPTs → Create / Configure).

2. **Actions** → **Create new action** → **Import from URL**:
   - URL: `https://<your-host>/openapi.json`  
   - Example: `https://qbr-agent.fly.dev/openapi.json`

   If you use a base path (e.g. `https://example.com/qbr`), use that as `QBR_PUBLIC_URL` and mount the app under `/qbr` so paths in the schema match.

3. **Authentication** (if you set `QBR_API_KEY`):
   - Type: **API Key**
   - Auth type: **Bearer** (or use **Custom** and header `X-API-Key`).
   - Key: paste your `QBR_API_KEY` (or leave blank and tell the GPT to use the user’s key).

4. **Instructions** for the GPT (example):

   ```
   You have access to the QBR Creator API. When the user wants to:
   - Ask about data or metrics: use the "ask" action with their question.
   - Generate a QBR report: use "ask" with a question like "Generate a QBR report for BRAND123 for 2024Q4", or first use "upload" if they provide a file, then "ask" with "generate a report from this file".
   - List documents: use the "documents" action.
   - Download a deck: use the "download_deck" action with brand_id and quarter, or tell the user the download URL.
   ```

5. **Test** from the GPT: e.g. “What can you do?” or “Generate a QBR for BRAND123 for 2024Q4” (after data is uploaded or available).

**Main actions (from OpenAPI):**

| Action | Method | Purpose |
|--------|--------|---------|
| `ask` | POST /ask | Send a natural-language question; agent uses tools and returns an answer (search, metrics, generate report). |
| `upload` | POST /upload | Upload a CSV/Excel/PDF/etc.; file is parsed and indexed. |
| `documents` | GET /documents | List ingested documents (doc_id, filename, brand_id, quarter). |
| `download_deck` | GET /download/deck/{brand_id}/{quarter} | Get the latest generated QBR PowerPoint. |

---

## 3. Connectors (Zapier, n8n, Make, or custom HTTP)

The same API is REST over HTTPS. Any connector that can do HTTP can call it.

**Base URL:** `QBR_PUBLIC_URL` (e.g. `https://qbr-agent.fly.dev`).

**Auth (if `QBR_API_KEY` is set):**

- Header: `Authorization: Bearer <QBR_API_KEY>`  
- Or: `X-API-Key: <QBR_API_KEY>`

**Typical calls:**

- **Ask (main agent entrypoint)**  
  `POST /ask`  
  Body (JSON): `{"question": "Generate a QBR report for BRAND123 for 2024Q4"}`  
  Optional context: `{"question": "...", "recent_upload": {"filename": "x.csv", "brand_id": "BRAND123", "quarter": "2024Q4"}}`

- **Upload**  
  `POST /upload`  
  Body: `multipart/form-data` with field `file` = the file.

- **List documents**  
  `GET /documents`  
  Returns: `{"documents": [...]}`

- **Download deck**  
  `GET /download/deck/{brand_id}/{quarter}`  
  Returns: binary `.pptx` (e.g. save to file or pass to next step).

Use your connector’s “HTTP Request” or “Webhook” node with the same method, URL, headers, and body. OpenAPI schema is at `GET /openapi.json` for reference.

---

## 4. OpenAPI schema details

- **URL:** `GET /openapi.json` (or `/openapi.json` on your hosted base URL).
- **Server:** If `QBR_PUBLIC_URL` is set, the schema’s `servers` array uses it so GPT and tools resolve paths correctly.
- **Security:** If `QBR_API_KEY` is set, the schema includes `securitySchemes.ApiKeyAuth` and `security: [{"ApiKeyAuth": []}]` so GPT prompts for or sends the key.

No code change is needed for different hosts: set `QBR_PUBLIC_URL` and optionally `QBR_API_KEY` in the environment of the deployed app.

---

## 5. Checklist for “GPT Store or connectors hosted apps”

1. Deploy the FastAPI app (e.g. Railway, Fly, Render) with HTTPS.
2. Set `QBR_PUBLIC_URL` to the public base URL and, for production, set `QBR_API_KEY`.
3. Ensure `OPENAI_API_KEY` (or `ANTHROPIC_API_KEY`) is set on the host so the agent can run.
4. **GPT Store:** Create a Custom GPT → Actions → Import from URL → `https://<your-host>/openapi.json` → configure auth (Bearer with `QBR_API_KEY`) and instructions.
5. **Other connectors:** Use the same base URL and auth in your connector’s HTTP nodes; refer to `POST /ask`, `POST /upload`, `GET /documents`, `GET /download/deck/...` as needed.

The agent logic (LangGraph, tools, pipeline) is unchanged; it is the same app you run locally, now callable from GPT Store and any HTTP-based connector.
