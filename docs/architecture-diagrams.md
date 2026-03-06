# QBR Creator – Architecture diagrams (Mermaid)

Production-grade diagrams for architecture, sequence, and pipeline. Render in GitHub by viewing this file or embedding the code blocks in any Markdown that supports Mermaid.

---

## 1. System context (C4 – Level 1)

High-level: who uses the system and what external systems it talks to.

```mermaid
flowchart TB
  subgraph users [Users]
    BrandOps["Brand Ops / Account Teams"]
    InternalUI["Internal Ops Portal"]
    Scheduler["Batch Scheduler"]
  end

  subgraph qbrsystem [QBR Creator System]
    QBRCreator["QBR Creator\n(API + Workers)"]
  end

  subgraph externals [External Systems]
    DW["Data Warehouse\n(Redshift / Snowflake)"]
    Storage["Object Storage\n(S3)"]
    Notifications["Email / Sharepoint"]
  end

  BrandOps -->|"Trigger QBR\nDownload deck"| InternalUI
  InternalUI -->|"POST /qbr\nGET result"| QBRCreator
  Scheduler -->|"Enqueue jobs\nper quarter"| QBRCreator
  QBRCreator -->|"Query KPIs\nHistorical snapshots"| DW
  QBRCreator -->|"Read template\nWrite deck + logs"| Storage
  QBRCreator -.->|"Optional: notify"| Notifications
```

---

## 2. Container diagram (C4 – Level 2)

Main building blocks inside the QBR Creator system.

```mermaid
flowchart TB
  subgraph ingress [Ingress]
    APIGateway["API Gateway\n(REST)"]
  end

  subgraph app [Application]
    QBRApi["qbr-api\n(Lambda)"]
    QBRWorker["qbr-worker\n(Lambda)"]
    BatchScheduler["qbr-batch-scheduler\n(Lambda)"]
  end

  subgraph messaging [Messaging]
    SQS["SQS\nqbr-jobs"]
  end

  subgraph data [Data]
    MetadataDB["Metadata DB\n(Aurora / DynamoDB)"]
    S3["S3\n(templates, decks, snapshots, logs)"]
    DW["Data Warehouse"]
  end

  APIGateway --> QBRApi
  QBRApi --> SQS
  QBRApi --> MetadataDB
  BatchScheduler --> QBRApi
  SQS --> QBRWorker
  QBRWorker --> MetadataDB
  QBRWorker --> S3
  QBRWorker --> DW
```

---

## 3. Sequence diagram – On-demand QBR generation

End-to-end flow from trigger to deck and insights log.

```mermaid
sequenceDiagram
  autonumber
  participant Client
  participant APIGateway
  participant QBRApi as qbr-api
  participant MetadataDB as Metadata DB
  participant SQS
  participant QBRWorker as qbr-worker
  participant S3
  participant DW as Data Warehouse

  Client->>APIGateway: POST /qbr { brand_id, quarter }
  APIGateway->>QBRApi: Invoke
  QBRApi->>MetadataDB: INSERT qbr_jobs (PENDING)
  QBRApi->>SQS: SendMessage(job_id, brand_id, quarter)
  QBRApi-->>Client: 202 { job_id }

  SQS->>QBRWorker: Event (message)
  QBRWorker->>MetadataDB: UPDATE qbr_jobs RUNNING
  QBRWorker->>DW: Query last quarter + history KPIs
  DW-->>QBRWorker: KPI rows
  QBRWorker->>QBRWorker: Ingest, normalize, DQ checks
  QBRWorker->>S3: GetObject(snapshots/{brand}/{prior}.json)
  S3-->>QBRWorker: Prior snapshots (optional)
  QBRWorker->>QBRWorker: Merge + compute_trends, trend_views
  QBRWorker->>QBRWorker: Generate insights, build DeckModel
  QBRWorker->>S3: GetObject(templates/master.potx)
  S3-->>QBRWorker: Master template
  QBRWorker->>QBRWorker: assemble_pptx
  QBRWorker->>S3: PutObject(decks/{brand}/{quarter}.pptx)
  QBRWorker->>S3: PutObject(insights/...json, ...csv)
  QBRWorker->>S3: PutObject(snapshots/{brand}/{quarter}.json)
  QBRWorker->>MetadataDB: UPDATE qbr_jobs SUCCEEDED + URLs

  Client->>APIGateway: GET /qbr/result/{job_id}
  APIGateway->>QBRApi: Invoke
  QBRApi->>MetadataDB: SELECT deck_url, insights_url
  QBRApi-->>Client: Signed URLs (deck, JSON, CSV)
```

---

## 4. Sequence diagram – Batch quarterly run

Scheduler enqueues one job per brand; workers process in parallel.

```mermaid
sequenceDiagram
  autonumber
  participant EventBridge
  participant BatchLambda as qbr-batch-scheduler
  participant MetadataDB as Metadata DB
  participant SQS
  participant Worker1 as qbr-worker 1
  participant Worker2 as qbr-worker 2
  participant WorkerN as qbr-worker N

  EventBridge->>BatchLambda: Scheduled trigger (e.g. 5th day after quarter end)
  BatchLambda->>MetadataDB: SELECT brand_id FROM brands WHERE status = active
  MetadataDB-->>BatchLambda: [BRAND1, BRAND2, ... BRAND1300]
  loop For each brand
    BatchLambda->>SQS: SendMessage(job_id, brand_id, quarter)
  end
  BatchLambda-->>EventBridge: Done

  par Worker pool
    SQS->>Worker1: Message (BRAND1)
    Worker1->>Worker1: Full pipeline → S3, DB
    SQS->>Worker2: Message (BRAND2)
    Worker2->>Worker2: Full pipeline → S3, DB
    SQS->>WorkerN: Message (BRAND1300)
    WorkerN->>WorkerN: Full pipeline → S3, DB
  end
```

---

## 5. Data pipeline (processing stages)

Logical flow of data through the agent from raw input to deck and logs.

```mermaid
flowchart LR
  subgraph input [Input]
    RawData["Raw data\n(CSV / DW query)"]
    MasterTemplate["Master template\n(.potx)"]
    Config["Config\n(outline, mapping, baseline KPIs)"]
  end

  subgraph stage1 [Ingest]
    Ingest["ingest_quarterly_file"]
    Normalize["Normalize to\ncanonical schema"]
    DQ["Data quality\nchecks"]
  end

  subgraph stage2 [Historical]
    SnapshotLoad["Load historical\nsnapshots"]
    Merge["Merge current +\nprior quarters"]
  end

  subgraph stage3 [Trends]
    ComputeTrends["compute_trends\nQoQ, MoM"]
    TrendViews["build_trend_views\ncallouts, spikes, drops"]
  end

  subgraph stage4 [Insights]
    Narratives["generate_insights\nnarrative text"]
    DeckModel["Build DeckModel\nsections, slides, visuals"]
  end

  subgraph stage5 [Output]
    AssemblePPT["assemble_pptx"]
    WriteLogs["write_insights_json/csv"]
    SaveSnapshot["save_snapshot"]
  end

  subgraph outputs [Outputs]
    PPTX["Deck .pptx"]
    InsightsJSON["Insights JSON\n+ trend_views"]
    InsightsCSV["Insights CSV"]
    SnapshotOut["KPI snapshot\nJSON"]
  end

  RawData --> Ingest
  Config --> Ingest
  Ingest --> Normalize --> DQ
  DQ --> SnapshotLoad
  SnapshotLoad --> Merge
  Merge --> ComputeTrends --> TrendViews
  TrendViews --> Narratives --> DeckModel
  MasterTemplate --> AssemblePPT
  DeckModel --> AssemblePPT
  AssemblePPT --> PPTX
  Narratives --> WriteLogs
  TrendViews --> WriteLogs
  WriteLogs --> InsightsJSON
  WriteLogs --> InsightsCSV
  DQ --> SaveSnapshot
  SaveSnapshot --> SnapshotOut
```

**AI step:** The “generate_insights” / narrative stage (Stage 4 in the diagram) is the only step that calls an LLM (reasoning adapter). In **dev** with no `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`, a template fallback runs so the pipeline completes without an API call. See `config/ai_config.yaml` and the README section “AI layer and API keys”.

---

## 6. Pipeline (vertical – stage detail)

Same pipeline with more detail per stage; useful for runbooks.

```mermaid
flowchart TB
  subgraph s1 [Stage 1: Ingest and normalize]
    A1["Accept raw file or DW export"]
    A2["Apply field_mapping.yaml"]
    A3["Emit KPIRecord + MetricDefinition"]
    A4["Emit DataQualityIssue list"]
    A1 --> A2 --> A3 --> A4
  end

  subgraph s2 [Stage 2: Historical context]
    B1["Resolve snapshot_dir"]
    B2["list_quarters_available for brand"]
    B3["load_historical_snapshots (N quarters)"]
    B4["snapshot_to_kpi_records per snapshot"]
    B5["Merge with current KPIs"]
    B1 --> B2 --> B3 --> B4 --> B5
  end

  subgraph s3 [Stage 3: Trend analysis]
    C1["group_kpis_by_metric"]
    C2["compute_trends: series, QoQ, MoM"]
    C3["Spike/drop detection"]
    C4["build_trend_views: callouts"]
    C1 --> C2 --> C3 --> C4
  end

  subgraph s4 [Stage 4: Insights and deck model]
    D1["generate_insights_for_trends"]
    D2["Map to sections/slides per qbr_outline"]
    D3["DeckModel: exec summary, baseline table, chart"]
    D1 --> D2 --> D3
  end

  subgraph s5 [Stage 5: Persist]
    E1["assemble_pptx to file"]
    E2["write_insights_json (with trend_views)"]
    E3["write_insights_csv"]
    E4["save_snapshot for this quarter"]
    E1 --> E2 --> E3 --> E4
  end

  s1 --> s2 --> s3 --> s4 --> s5
```

---

## 7. AWS deployment topology

Where components run and how they connect (VPC, endpoints).

```mermaid
flowchart TB
  subgraph internet [Internet / Corp network]
    Client["Internal clients"]
  end

  subgraph aws [AWS Cloud]
    subgraph edge [Edge]
      APIGw["API Gateway"]
    end

    subgraph vpc [VPC]
      subgraph priv [Private subnets]
        LambdaApi["Lambda\nqbr-api"]
        LambdaWorker["Lambda\nqbr-worker"]
        LambdaBatch["Lambda\nqbr-batch-scheduler"]
      end
      subgraph data_plane [Data plane]
        RDS["Aurora Serverless\n(Metadata DB)"]
      end
    end

    subgraph managed [Managed services]
      SQS["SQS\nqbr-jobs"]
      S3["S3\nBuckets"]
      EventBridge["EventBridge\nRules"]
    end
  end

  subgraph external_svc [External]
    DW["Data Warehouse\n(VPC peering or private link)"]
  end

  Client --> APIGw
  APIGw --> LambdaApi
  LambdaApi --> SQS
  LambdaApi --> RDS
  EventBridge --> LambdaBatch
  LambdaBatch --> LambdaApi
  SQS --> LambdaWorker
  LambdaWorker --> RDS
  LambdaWorker --> S3
  LambdaWorker --> DW
```

---

## 8. Data stores and artifact flow

What is stored where and how artifacts are produced and consumed.

```mermaid
flowchart LR
  subgraph sources [Sources]
    DW["Data Warehouse\nKPI facts"]
    Upload["Uploaded\nmaster .potx"]
  end

  subgraph processing [Processing]
    Worker["qbr-worker"]
  end

  subgraph s3_layout [S3 layout]
    BucketT["qbr-templates/\nmaster.potx"]
    BucketD["qbr-decks/\n{brand_id}/{quarter}.pptx"]
    BucketI["qbr-insights/\n{brand_id}/{quarter}.json|csv"]
    BucketSnap["qbr-snapshots/\n{brand_id}/{quarter}.json"]
  end

  subgraph db [Metadata DB]
    TJobs["qbr_jobs"]
    TBrands["brands"]
    TInsights["insights_index"]
  end

  DW -->|"Query per brand/quarter"| Worker
  Upload --> BucketT
  BucketT -->|"Read at run time"| Worker
  Worker -->|"PutObject"| BucketD
  Worker -->|"PutObject"| BucketI
  Worker -->|"PutObject"| BucketSnap
  Worker -->|"UPDATE status, URLs"| TJobs
  Worker -->|"Read active brands"| TBrands
  Worker -->|"INSERT insight rows"| TInsights
  BucketSnap -->|"GetObject prior quarters"| Worker
```

---

## Usage

- **GitHub**: View this file in the repo; GitHub renders Mermaid in Markdown.
- **Confluence / Notion**: Paste each code block into a Mermaid macro or diagram block.
- **Miro / Lucidchart**: Use these as the authoritative flow; redraw with your tool’s shapes and styling if needed.
- **Export**: Use [Mermaid Live](https://mermaid.live) or `mmdc` (Mermaid CLI) to export PNG/SVG from the code blocks.
