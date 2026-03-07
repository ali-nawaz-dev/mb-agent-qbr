# QBR Creator – Full System Architecture

High-level architecture for the current build: AI agent (chat UI + API), document ingestion, structured + vector store, and the seven-step QBR pipeline.

---

## 1. System context (C4 Level 1)

```mermaid
flowchart TB
  subgraph users [Users]
    User["User (Browser)"]
    CLI["CLI / Scripts"]
    MCP["MCP Client (e.g. GPT)"]
  end

  subgraph qbr [QBR Creator]
    API["FastAPI App\n(Upload, Ask, Download)"]
    Agent["LangGraph Agent\n(Tools + LLM)"]
    Pipeline["Seven-Step Pipeline\n(Ingest → Deck → Log)"]
  end

  subgraph storage [Storage & External]
    Uploads["uploads/"]
    DataStore["data_store/"]
    Outputs["outputs/"]
    S3["AWS S3\n(optional)"]
    LLM["OpenAI / Anthropic"]
  end

  User -->|"Chat, Upload, Download"| API
  CLI -->|"run_pipeline()"| Pipeline
  MCP -->|"run_qbr tool"| Pipeline

  API --> Agent
  API --> Uploads
  API --> DataStore
  Agent -->|"Tool calls"| DataStore
  Agent -->|"run_qbr_report"| Pipeline
  Agent -->|"list_s3, load_s3"| S3
  Agent -->|"Reasoning"| LLM

  Pipeline --> Uploads
  Pipeline --> Outputs
  Pipeline --> LLM
```

---

## 2. Container diagram (main components)

```mermaid
flowchart TB
  subgraph frontend [Frontend]
    UI["Static Chat UI\n(index.html)"]
  end

  subgraph api [API Layer]
    FastAPI["FastAPI\napp/main.py"]
  end

  subgraph agent_layer [Agent Layer]
    LangGraph["LangGraph Graph\nagent/graph.py"]
    Run["run_agent()\nagent/run.py"]
    Tools["Tools\nagent/tools.py"]
  end

  subgraph ingestion [Ingestion]
    Parsers["Parsers\nparsers/"]
    StructStore["Structured Store\nstore/structured.py"]
    VectorStore["Vector Store\nstore/vector_store.py"]
    S3Client["S3 Client\nstore/s3_client.py"]
  end

  subgraph pipeline [QBR Pipeline]
    Ingest["Step 1: Ingest"]
    DQ["Step 2: DQ"]
    Reasoning["Step 3: Reasoning (AI)"]
    Trends["Step 4–5: Trends, Narrative"]
    Deck["Step 6: Deck"]
    Log["Step 7: Insights Log"]
  end

  UI -->|"HTTP"| FastAPI
  FastAPI --> Run
  Run --> LangGraph
  LangGraph --> Tools
  Tools --> StructStore
  Tools --> VectorStore
  Tools --> S3Client
  Tools -->|"generate_qbr_report"| Pipeline

  FastAPI --> Parsers
  Parsers --> StructStore
  Parsers --> VectorStore

  Ingest --> DQ --> Reasoning --> Trends --> Deck --> Log
```

---

## 3. Data flow (upload → ask → report)

```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI
  participant Parser as Parsers
  participant Struct as Structured Store
  participant Vec as Vector Store
  participant Agent as LangGraph Agent
  participant Pipe as QBR Pipeline

  U->>API: POST /upload (file)
  API->>Parser: parse_document(path)
  Parser-->>API: ExtractedDocument
  API->>Struct: save_extracted(doc_id, extracted)
  API->>Vec: add_document(doc_id, text, metadata)
  API-->>U: { doc_id, filename, brand_id, quarter }

  U->>API: POST /ask { question, recent_upload? }
  API->>Agent: run_agent(question, recent_upload)
  Agent->>Agent: LLM + tool selection
  Agent->>Struct: get_metrics / list_documents
  Agent->>Vec: search_documents (via search_docs)
  Agent->>Pipe: run_qbr_report(brand_id, quarter)
  Pipe-->>Agent: deck_path, status
  Agent-->>API: answer (e.g. "Download: /download/deck/...")
  API-->>U: { answer }

  U->>API: GET /download/deck/{brand_id}/{quarter}
  API-->>U: .pptx file
```

---

## 4. Component dependency overview

```mermaid
flowchart LR
  subgraph external [External]
    Env[".env / env vars"]
    Master["assets/qbr_master_template.potx"]
    Config["config/*.yaml"]
  end

  subgraph app [app]
    Main["main.py"]
    Settings["settings.py"]
  end

  subgraph agent [agent]
    Graph["graph.py"]
    Run["run.py"]
    Tools["tools.py"]
  end

  subgraph store [store]
    Struct["structured.py"]
    Vector["vector_store.py"]
    S3["s3_client.py"]
  end

  subgraph parsers [parsers]
    Parse["parse_document()"]
  end

  subgraph qbr_agent [qbr_agent]
    Pipeline["pipeline.py"]
    Ingest["ingest.py"]
    Reasoning["reasoning_adapter.py"]
  end

  Main --> Run
  Main --> Settings
  Main --> Parse
  Main --> Struct
  Main --> Vector
  Run --> Graph
  Graph --> Tools
  Tools --> Struct
  Tools --> Vector
  Tools --> S3
  Tools --> Pipeline
  Parse --> Struct
  Pipeline --> Ingest
  Pipeline --> Reasoning
  Pipeline --> Config
  Pipeline --> Master
  Graph --> Env
  Reasoning --> Env
```

---

## 5. Deployment view (single process)

Current default: one process runs the FastAPI app; the agent and pipeline run in-process. No separate queue or worker.

```mermaid
flowchart TB
  subgraph host [Single Host]
    Uvicorn["uvicorn app.main:app"]
    FastAPI["FastAPI"]
    Agent["LangGraph Agent"]
    Pipeline["qbr_agent.pipeline"]
  end

  subgraph disk [Local Disk]
    Uploads["uploads/"]
    DataStore["data_store/"]
    Outputs["outputs/"]
  end

  subgraph cloud [Cloud]
    OpenAI["OpenAI API"]
    Anthropic["Anthropic API"]
    S3["AWS S3"]
  end

  Uvicorn --> FastAPI
  FastAPI --> Agent
  FastAPI --> Uploads
  FastAPI --> DataStore
  Agent --> Pipeline
  Agent --> OpenAI
  Agent --> Anthropic
  Agent --> S3
  Pipeline --> Outputs
  Pipeline --> DataStore
  Pipeline --> Uploads
  Pipeline --> OpenAI
  Pipeline --> Anthropic
```

For production scaling (e.g. Lambda, workers, SQS), see `docs/architecture-aws-lambda.md`.
