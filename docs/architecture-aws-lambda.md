## QBR Creator – AWS Lambda Architecture

This document describes how to deploy the QBR Creator agent into production on AWS using Lambda, API Gateway, SQS, and EventBridge.

### 1. High-level architecture

At a high level, the system looks like this:

- **API Gateway (REST)** exposes an internal API for triggering QBR generation and fetching status/results.
- **Lambda: `qbr-api`** receives requests, validates input, writes job metadata, and enqueues work.
- **Amazon SQS (`qbr-jobs` queue)** buffers QBR generation jobs.
- **Lambda: `qbr-worker`** (triggered by SQS) runs the `qbr_agent` pipeline to generate decks and insights logs.
- **Amazon EventBridge** periodically triggers a batch scheduler Lambda to enqueue jobs for all active brands each quarter.
- **Aurora Serverless (or DynamoDB)** stores metadata (brands, jobs, metric definitions, insights index).
- **S3** stores templates, generated decks, and insights logs.
- **A data warehouse** (e.g. Redshift, Snowflake, BigQuery) is the source of truth for KPI data.

```mermaid
flowchart LR
  ui[InternalUI] --> apiGw[APIGateway]
  scheduler[EventBridgeScheduler] --> batchLambda[Lambda qbr-batch-scheduler]
  apiGw --> apiLambda[Lambda qbr-api]
  batchLambda --> apiLambda
  apiLambda --> sqs[AmazonSQS qbr-jobs]
  sqs --> workerLambda[Lambda qbr-worker]
  workerLambda --> warehouse[DataWarehouse]
  workerLambda --> s3[S3 Buckets]
  workerLambda --> db[MetadataDB]
  s3 --> consumers[BrandOps/Stakeholders]
```

### 2. AWS components

#### 2.1 API Gateway + `qbr-api` Lambda

**API Gateway**

- REST API (internal-only or protected via IAM/OIDC).
- Routes:
  - `POST /qbr` – trigger QBR generation for a brand and quarter.
  - `GET /qbr/status/{job_id}` – check job status.
  - `GET /qbr/result/{job_id}` – get signed URLs for artifacts.

**Lambda: `qbr-api`**

- Implemented in your language of choice (Python, Node, etc.).
- Responsibilities:
  - Authenticate/authorize the caller.
  - Validate request body (`brand_id`, `quarter`, optional `data_source` overrides).
  - Insert a row into the `qbr_jobs` table with status `PENDING`.
  - Publish a message to SQS (`qbr-jobs` queue) with:
    - `job_id`, `brand_id`, `quarter`, `data_source`, `options`.
  - For status/result endpoints, read from `qbr_jobs` and return current state and signed S3 URLs.

#### 2.2 SQS (`qbr-jobs` queue)

- Durable, scalable job buffer between API and workers.
- Recommended settings:
  - Standard queue (FIFO only if strict ordering is required per brand).
  - Visibility timeout >= maximum expected Lambda runtime.
  - Dead-letter queue for poison messages and repeated failures.

**Message schema (example)**

```json
{
  "job_id": "uuid",
  "brand_id": "BRAND123",
  "quarter": "2024Q4",
  "data_source": {
    "type": "warehouse_query",
    "query_id": "qbr_last_quarter"
  },
  "options": {
    "priority": "normal"
  }
}
```

#### 2.3 `qbr-worker` Lambda

**Trigger**: SQS (`qbr-jobs` queue) as an event source.

**Responsibilities per message/job**:

1. **Initialization**
   - Parse SQS message and load configuration (`field_mapping.yaml`, `baseline_kpis.yaml`, `qbr_outline.yaml`).
   - Update `qbr_jobs` row in the metadata DB to `RUNNING`.

2. **Data fetch & ingestion**
   - If `data_source.type = warehouse_query`:
     - Use a secure connection (VPC + IAM/secret) to query the data warehouse for last‑quarter KPIs for the target brand.
     - Materialize results to a temporary CSV/Parquet file in `/tmp` or directly as a DataFrame.
   - If `data_source.type = file`:
     - Read a pre‑exported file from S3 (e.g. `s3://kpi-exports/{brand_id}/{quarter}.csv`).
   - Call `qbr_agent.ingest.ingest_quarterly_file()` to normalize into `KPIRecord` objects and collect `DataQualityIssue`s.

3. **Historical & trend analysis**
   - **Prior QBRs / KPI snapshots**: Load historical KPI records for the brand from:
     - **Snapshot store** (preferred): S3 prefix `qbr-snapshots/{brand_id}/{quarter}.json` written after each run via `qbr_agent.snapshot_store.save_snapshot()`. Use `load_historical_snapshots()` to merge the last N quarters with current data for true QoQ.
     - Or the data warehouse (dedicated `brand_kpi_facts` or history table).
   - Merge current-quarter KPIs with historical snapshot records, then call `qbr_agent.history_service.compute_trends()` on the combined list to get QoQ/MoM, spikes, and drops.
   - Build **trend views** with `qbr_agent.trend_views.build_trend_views()` (QoQ, MoM, callouts such as "New high", "First decline", definition-change flags). Include `trend_views` in the insights JSON for auditability and the dashboard.

4. **Insight & narrative generation**
   - Use `qbr_agent.narrative_prompts.generate_insights_for_trends()` to create human‑readable summaries for each significant change.
   - Optionally, call an external LLM via an `LLMAdapter` for richer narratives (with retries and fallbacks).
   - Persist insights:
     - To S3 as JSON/CSV via `qbr_agent.insights_log.write_insights_json` and `write_insights_csv`.
     - To the metadata DB in an `insights_index` table for querying.

5. **Deck assembly**
   - Fetch the MB‑approved master template from S3 (e.g. `s3://qbr-templates/qbr_master_template.potx`) into `/tmp`.
   - Build a `DeckModel` that follows the outline in `config/qbr_outline.yaml` (using trend views and insights for charts/tables/narrative).
   - Call `qbr_agent.deck_assembler.assemble_pptx()` to generate the PowerPoint file using `python-pptx`.
   - Upload the resulting `.pptx` to S3 at:
     - `s3://qbr-decks/{brand_id}/{quarter}/{brand_id}_{quarter}_QBR.pptx`.

6. **Snapshot & job completion**
   - **Save KPI snapshot**: Call `qbr_agent.snapshot_store.save_snapshot()` and upload to S3 at `qbr-snapshots/{brand_id}/{quarter}.json` so the next run can load prior quarters for QoQ.
   - Update the `qbr_jobs` row:
     - `status = SUCCEEDED` (or `FAILED` on error).
     - `deck_url`, `insights_json_url`, `insights_csv_url`.
     - `finished_at` timestamp and optional `error_message`.
   - Errors:
     - Log detailed information to CloudWatch Logs.
     - Allow SQS/Lambda to handle retries; unresolved failures eventually land in the DLQ.

**Scaling**

- Concurrency is controlled by Lambda concurrency limits and SQS batch size.
- Autoscaling is effectively driven by:
  - SQS queue depth.
  - Lambda reserved concurrency for `qbr-worker`.
- Set appropriate timeouts and memory (e.g. 2–3GB and 5–10 minutes) to comfortably handle PPTX generation.

#### 2.4 EventBridge + `qbr-batch-scheduler` Lambda

**EventBridge rule**

- Schedule expression, e.g. `cron(0 6 5 1,4,7,10 ? *)` (5th day after quarter end).
- Target: `qbr-batch-scheduler` Lambda.

**Lambda: `qbr-batch-scheduler`**

- Responsibilities:
  - Query the metadata DB for all active brands (`SELECT brand_id FROM brands WHERE status='active'`).
  - For each brand:
    - Compute the target quarter (e.g. `2024Q4`).
    - Call `POST /qbr` on the API Gateway, or directly send a message to SQS.
  - Optionally:
    - Write a record to a `qbr_batches` table with a list of created `job_id`s for tracking.

This approach reuses the same pipeline for both on‑demand and scheduled runs.

### 3. Data and storage design

#### 3.1 S3 buckets

Recommended S3 layout:

- `qbr-templates/qbr_master_template.potx`
- `qbr-decks/{brand_id}/{quarter}/{brand_id}_{quarter}_QBR.pptx`
- `qbr-insights/{brand_id}/{quarter}/{brand_id}_{quarter}_insights.json` (includes `trend_views` for auditability)
- `qbr-insights/{brand_id}/{quarter}/{brand_id}_{quarter}_insights.csv`
- `qbr-snapshots/{brand_id}/{quarter}.json` – KPI snapshot for this brand/quarter (used as historical context for next run’s QoQ/trend views).
- Optional:
  - `qbr-logs/llm/{job_id}.json` – LLM prompts/responses for audit.

#### 3.2 Metadata database (Aurora or DynamoDB)

Example relational model (Aurora):

- `brands`
  - `brand_id` (PK)
  - `name`
  - `segment`
  - `status` (`active`, `paused`, `inactive`)
  - `owner_team`

- `qbr_jobs`
  - `job_id` (PK)
  - `brand_id` (FK → `brands`)
  - `quarter`
  - `status` (`PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`)
  - `deck_url`
  - `insights_json_url`
  - `insights_csv_url`
  - `started_at`, `finished_at`
  - `error_message`

- `metric_definitions`
  - `metric_id` (PK)
  - `name`, `description`, `unit`, `category`
  - `is_baseline`, `priority`
  - `definition_version`, `effective_from`, `effective_to`

- `insights_index`
  - `insight_id` (PK)
  - `job_id` (FK → `qbr_jobs`)
  - `brand_id`
  - `quarter`
  - `metric_id`
  - `insight_type`
  - `summary_text`
  - `slide_id`
  - `section_name`
  - `impact_score`
  - `created_at`

If you prefer DynamoDB, use composite keys like `PK = JOB#<job_id>`, `SK = INSIGHT#<insight_id>` or `PK = BRAND#<brand_id>`, `SK = QBR#<quarter>#JOB#<job_id>`.

### 4. Security and networking

- Run `qbr-api` and `qbr-worker` Lambdas inside a **VPC** with:
  - Private subnets for Aurora and data warehouse access.
  - VPC endpoints for S3 and Secrets Manager.
- Use **IAM roles** for:
  - `qbr-api-role`:
    - `sqs:SendMessage` to `qbr-jobs`.
    - `rds-db:connect` / `dynamodb:*` as needed.
  - `qbr-worker-role`:
    - `sqs:ReceiveMessage`, `DeleteMessage` from `qbr-jobs`.
    - `s3:GetObject` (templates), `s3:PutObject` (decks/logs).
    - Warehouse access (e.g. `kms:Decrypt` + JDBC creds from Secrets Manager).
    - RDS/DynamoDB access for job and metrics tables.
- Use **API Gateway auth**:
  - IAM auth, Cognito, or a custom authorizer integrated with your IdP for internal users.

### 5. Observability and operations

- **CloudWatch Logs**
  - Structured logging from `qbr-api`, `qbr-worker`, and `qbr-batch-scheduler`.
  - Include `job_id`, `brand_id`, `quarter`, and processing phase in log entries.

- **CloudWatch Metrics**
  - Custom metrics:
    - `qbr_jobs_total`, `qbr_jobs_failed`, `qbr_jobs_succeeded`.
    - `qbr_job_duration_seconds`.
    - `qbr_worker_invocations`, `qbr_worker_errors`.
  - SQS metrics:
    - ApproximateNumberOfMessagesVisible (queue depth).
    - ApproximateAgeOfOldestMessage.

- **Alarms**
  - High job failure rate for a batch window.
  - SQS queue depth consistently above threshold.
  - No completed jobs in a given time window during a scheduled run.

### 6. Overview dashboard

An **overview dashboard** gives visibility into each requirement area: template governance, ingestion/normalization, metric selection, historical snapshots and trend views, deck generation, insights log, and execution. See **`docs/dashboard-requirements.md`** for the full spec.

- **Local / dev**: Run the Streamlit dashboard from the repo root:
  - `streamlit run dashboard/overview.py`
  - It reads from local `config/`, `outputs/`, and `assets/` to show template status, baseline KPIs, last run’s insights and trend views, snapshot availability, and output counts.
- **Production**: Back the same views with APIs that read from S3, RDS/DynamoDB (`qbr_jobs`, `insights_index`), and config store; optionally embed the Streamlit app behind an internal gateway or reimplement the panels in your BI tool.

### 7. Deployment notes

- Package the `qbr_agent` Python package with your Lambda deployment artifact (or a Lambda layer).
- Use infrastructure-as-code (CloudFormation, SAM, CDK, or Terraform) to:
  - Provision API Gateway, Lambdas, SQS, EventBridge rules, S3 buckets, and DB.
  - Configure IAM roles and security groups.
- For large numbers of brands:
  - Control `qbr-worker` concurrency to avoid overloading the data warehouse.
  - Consider sharding brands by segment or region to distribute load across time windows.

