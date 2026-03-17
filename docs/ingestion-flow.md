# QBR Creator — Ingestion Flow

> How brand data gets from S3 (or a file upload) into a QBR deck.

---

## Full End-to-End Flow

```mermaid
flowchart TD
    %% ── SOURCES ──────────────────────────────────────────────
    subgraph SOURCES["📥  Data Sources"]
        A1["🌐  Browser Upload\nPOST /upload\n(drag & drop CSV/Excel/PDF/PPT)"]
        A2["🤖  GPT / MCP Action\nPOST /ingest\n(JSON text or base64)"]
        A3["☁️  Amazon S3\nPOST /ingest/s3\n(S3_BUCKET + S3_PREFIX env vars)"]
    end

    %% ── ACQUIRE ──────────────────────────────────────────────
    subgraph ACQUIRE["⬇️  Acquire File"]
        B1["📄  Receive bytes\n(HTTP multipart)"]
        B2["📄  Decode JSON\n(text / base64)"]
        B3["📦  store/s3_client.py\nlist_folder() → download_file()\n❌ Raises on failure — no silent fallback"]
    end

    %% ── PARSE ────────────────────────────────────────────────
    subgraph PARSE["🔍  Parse  —  parsers/parse_document()"]
        C1["📊  CSV Parser\npandas read_csv\ncolumn alias mapping"]
        C2["📊  Excel Parser\nauto-detect best sheet\nKPI signal scoring"]
        C3["📑  PDF Parser\npdfplumber\ntable extraction"]
        C4["📽️  PPTX Parser\nslide text extraction"]
        C5["📄  TXT Parser\nraw text chunks"]
        C6(["📦  ExtractedDocument\nbrand_id · quarter\nmetrics · tables · raw_text"])
    end

    %% ── NORMALIZE ────────────────────────────────────────────
    subgraph NORMALIZE["🔄  Normalize  —  parsers/normalizer.py"]
        D1{"Which\ndata shape?"}
        D2["Shape A — Row-level table\nmetric_id · value · period\nbrand_id per row"]
        D3["Shape B — Flat metrics dict\ngmv=125k · roas=3.4 · ctr=0.08\n(from Excel / PDF aggregates)"]
        D4["📐  field_mapping.yaml\ncolumn alias → canonical name\ndimension mapping"]
        D5["🚦  DQ Checks\n• Missing brand_id / period\n• Non-numeric values\n• Zero sequences\n• Large QoQ drops (>60%)"]
        D6(["✅  KPIRecord[]\nbrand_id · metric_id\nperiod · value · dimensions\n\n+ MetricDefinition[]\n+ DQIssue[]"])
    end

    %% ── PERSIST ──────────────────────────────────────────────
    subgraph PERSIST["💾  Persist  —  parsers/ingestion_pipeline.py"]
        E1["🗂️  store/structured.py\ndocuments.json index\nextracted/{doc_id}.json"]
        E2["🔎  store/vector_store.py\nChromaDB\ntext → embeddings\n(semantic search)"]
        E3["📸  qbr_agent/snapshot_store.py\noutputs/snapshots/{brand}/{quarter}.json\nKPIRecords for pipeline Step 1"]
    end

    %% ── RESULT ───────────────────────────────────────────────
    E4(["📋  IngestionResult\ndoc_id · brand_id · quarter\nkpi_count · dq_issues\npreview rows"])

    %% ── PIPELINE ─────────────────────────────────────────────
    subgraph PIPELINE["⚙️  QBR Pipeline  —  qbr_agent/pipeline.py"]
        F1["Step 1 — Load KPIs\nsnapshot_store.load_snapshot()\n✅ Reads snapshot — never re-reads file"]
        F2["Step 2 — Data Quality\nAI interprets DQ flags"]
        F3["Step 3 — AI Insights\nOpenAI · Anthropic · Bedrock\nSelects 5–7 key metrics\n❌ No API key = hard error"]
        F4["Step 4 — Trend Analysis\nQoQ / MoM deltas\nhistorical snapshots"]
        F5["Step 5 — Narrative\nAI polishes prose\nexec summary + slide commentary"]
        F6["Step 6 — PPTX Assembly\npython-pptx\nmaster template + charts + tables"]
        F7["Step 7 — Insights Log\nJSON + CSV audit trail"]
    end

    %% ── OUTPUT ───────────────────────────────────────────────
    subgraph OUTPUT["📤  Outputs"]
        G1["📊  QBR Deck\n.pptx file\nGET /download/deck"]
        G2["📋  Insights Log\n.json + .csv\nGET /insights"]
        G3["📧  Email Notification\nReview link sent\napprove / deny / send"]
    end

    %% ── CONNECTIONS: Sources → Acquire ──────────────────────
    A1 --> B1
    A2 --> B2
    A3 --> B3

    %% ── Acquire → Parse ─────────────────────────────────────
    B1 & B2 --> C1
    B3 -->|".csv / .xlsx"| C1
    B1 & B2 & B3 --> C2
    B1 & B2 & B3 --> C3
    B1 & B2 & B3 --> C4
    B1 & B2 & B3 --> C5

    C1 & C2 & C3 & C4 & C5 --> C6

    %% ── Parse → Normalize ───────────────────────────────────
    C6 --> D1
    D1 -->|"has metric_id + value rows"| D2
    D1 -->|"has flat numeric dict"| D3
    D2 & D3 --> D4
    D4 --> D5
    D5 --> D6

    %% ── Normalize → Persist ─────────────────────────────────
    D6 --> E1
    D6 --> E2
    D6 --> E3
    E1 & E2 & E3 --> E4

    %% ── Persist → Pipeline ──────────────────────────────────
    E4 -->|"brand_id + quarter ready"| F1
    F1 --> F2 --> F3 --> F4 --> F5 --> F6 --> F7

    %% ── Pipeline → Output ───────────────────────────────────
    F6 --> G1
    F7 --> G2
    F7 --> G3

    %% ── Styling ─────────────────────────────────────────────
    classDef source    fill:#dbeafe,stroke:#3b82f6,color:#1e40af
    classDef acquire   fill:#ede9fe,stroke:#7c3aed,color:#4c1d95
    classDef parse     fill:#fef9c3,stroke:#ca8a04,color:#713f12
    classDef normalize fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef persist   fill:#ffedd5,stroke:#ea580c,color:#7c2d12
    classDef pipeline  fill:#fce7f3,stroke:#db2777,color:#831843
    classDef output    fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef result    fill:#f0fdf4,stroke:#22c55e,color:#14532d

    class A1,A2,A3 source
    class B1,B2,B3 acquire
    class C1,C2,C3,C4,C5,C6 parse
    class D1,D2,D3,D4,D5,D6 normalize
    class E1,E2,E3 persist
    class E4 result
    class F1,F2,F3,F4,F5,F6,F7 pipeline
    class G1,G2,G3 output
```

---

## Simplified View (What Happens at Each Stage)

```mermaid
flowchart LR
    S["📥 Source\nS3 / Upload / GPT"]
    P["🔍 Parse\nAny file format\n→ ExtractedDocument"]
    N["🔄 Normalize\nfield_mapping.yaml\n→ KPIRecord[]"]
    DQ["🚦 DQ Check\nValidate values\nFlag anomalies"]
    ST["💾 Store\nStructured + Vector\n+ KPI Snapshot"]
    AI["🧠 AI Pipeline\n7-step workflow\nInsights + Deck"]
    OUT["📊 QBR Deck\n+ Insights Log\n+ Email"]

    S -->|"bytes"| P
    P -->|"ExtractedDocument"| N
    N -->|"KPIRecord[]"| DQ
    DQ -->|"validated records"| ST
    ST -->|"snapshot ready"| AI
    AI --> OUT

    style S   fill:#dbeafe,stroke:#3b82f6
    style P   fill:#fef9c3,stroke:#ca8a04
    style N   fill:#dcfce7,stroke:#16a34a
    style DQ  fill:#fee2e2,stroke:#dc2626
    style ST  fill:#ffedd5,stroke:#ea580c
    style AI  fill:#fce7f3,stroke:#db2777
    style OUT fill:#e0f2fe,stroke:#0284c7
```

---

## Data Shape Decision (Inside Normalizer)

```mermaid
flowchart TD
    IN["ExtractedDocument\nfrom parser"]

    Q1{"Has table rows\nwith metric_id\n+ value columns?"}
    Q2{"Has flat\nmetrics dict?\ngmv=X, roas=Y ..."}
    Q3["❌ ValueError\n'No KPI records found'\nRe-check file format"]

    A["Shape A\nRow-level normalization\nOne KPIRecord per row\n\nmetric_id · value\nperiod · brand_id\ndimensions (channel, region)"]

    B["Shape B\nFlat dict normalization\nOne KPIRecord per metric key\n\nPeriod derived from\ndocument quarter label"]

    DQ["🚦 DQ Checks\nzero sequences\nextreme drops\nmissing fields"]
    OUT(["KPIRecord[]\nMetricDefinition[]\nDQIssue[]"])

    IN --> Q1
    Q1 -->|"Yes"| A
    Q1 -->|"No"| Q2
    Q2 -->|"Yes"| B
    Q2 -->|"No"| Q3
    A & B --> DQ
    DQ --> OUT

    style Q3 fill:#fee2e2,stroke:#dc2626
    style A  fill:#dcfce7,stroke:#16a34a
    style B  fill:#dcfce7,stroke:#16a34a
    style OUT fill:#f0fdf4,stroke:#22c55e
```

---

## What No Longer Happens (Removed)

| ❌ Before | ✅ After |
|---|---|
| Two separate ingestion paths (upload vs pipeline) | One unified path via `run_ingestion()` |
| Pipeline re-reads the raw file at Step 1 | Pipeline reads KPI snapshot written during ingest |
| S3 download failure returns `[]` silently | S3 failure raises `RuntimeError` with clear message |
| No API key → template fake insights generated | No API key → hard error with setup instructions |
| `load_s3_folder` duplicated persist logic | `load_s3_folder` calls `run_ingestion()` |

---

*Diagram rendered with [Mermaid](https://mermaid.js.org). Open in any Markdown viewer (GitHub, Notion, VSCode Preview) to see the visual.*
