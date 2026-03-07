# QBR Creator – Backend Folder Structure

Canonical layout of the backend (API, agent, parsers, store, pipeline, config). Omitted: `__pycache__/`, virtual env, IDE, and generated output content under `outputs/`, `data_store/chroma/`, `uploads/` (structure only).

```
QBR Creator/
├── app/                          # FastAPI application
│   ├── __init__.py
│   ├── main.py                   # App factory; includes api_router; routes: /, /api, openapi
│   ├── settings.py               # PROJECT_ROOT, UPLOAD_DIR, OUTPUTS_DIR, DATA_STORE_DIR, VECTOR_DB_DIR
│   ├── dependencies.py           # optional_api_key (auth for hosted API)
│   ├── api/                      # API route modules (architecture)
│   │   ├── __init__.py           # api_router (includes upload, query, report)
│   │   ├── upload_routes.py      # POST /upload (uses ingestion_pipeline)
│   │   ├── query_routes.py       # POST /ask, GET /documents, GET /documents/{doc_id}
│   │   └── report_routes.py      # GET /download/deck/{brand_id}/{quarter}
│   └── static/
│       └── index.html            # Chat UI (upload, ask, thinking, steps, download link)
│
├── agent/                        # LangGraph agent (tools + graph)
│   ├── __init__.py
│   ├── graph.py                  # build_agent(), StateGraph, tool bindings (search_docs, get_metrics, run_qbr_report, list_s3, load_s3)
│   ├── run.py                    # run_agent(question, recent_upload), system context builder
│   └── tools.py                  # search_documents, analyze_metrics, generate_chart, generate_qbr_report, list_s3_folder, load_s3_folder
│
├── parsers/                      # Document parsers → ExtractedDocument
│   ├── __init__.py               # parse_document(path) dispatcher
│   ├── schemas.py                # ExtractedDocument (source_path, source_type, quarter, brand_id, brand_name, metrics, slides, raw_text, tables)
│   ├── ingestion_pipeline.py     # run_ingestion(path, doc_id, original_filename): parse → save → vector → copy by brand/quarter
│   ├── csv_parser.py             # CSV → metrics, quarter from period/period_label, brand_id/brand_name
│   ├── excel_parser.py           # Excel (.xlsx/.xls) → same schema
│   ├── ppt_parser.py             # PowerPoint → slides, raw_text
│   ├── pdf_parser.py             # PDF → text, tables
│   └── txt_parser.py             # Plain text → raw_text
│
├── store/                        # Persistence and external data
│   ├── __init__.py
│   ├── structured.py             # documents index (documents.json) + extracted docs (extracted/{id}.json); save_extracted, list_documents, get_extracted, get_metrics_for_brand_quarter
│   ├── vector_store.py           # ChromaDB: add_document, search_documents (chunking, collection qbr_documents)
│   ├── vector_db.py              # Architecture naming: re-exports add_document, search_documents
│   └── s3_client.py              # list_folder(bucket, prefix), download_file(bucket, key, path)
│
├── qbr_agent/                    # Seven-step QBR pipeline
│   ├── __init__.py
│   ├── main.py                   # CLI entry; GenerationConfig, run_pipeline()
│   ├── pipeline.py               # step1_ingest → step2_data_quality → step3_reasoning → step4_trends → step5_narrative → step6_deck → step7_insights_log
│   ├── models.py                 # Brand, MetricDefinition, Period, KPIRecord, Insight, DeckModel, SectionModel, SlideModel, GenerationConfig, etc.
│   ├── ingest.py                 # Step 1: field mapping, normalization, KPI records, DQ issues
│   ├── reasoning_adapter.py      # Step 3: AI metric selection & insights (OpenAI, Anthropic, Bedrock); dev fallback
│   ├── history_service.py        # Step 4: trend computation (QoQ/MoM, spikes/drops)
│   ├── trend_views.py            # Trend views and callouts
│   ├── narrative_prompts.py      # Step 5: narrative drafting
│   ├── deck_assembler.py         # Step 6: PPTX from master template
│   ├── insights_log.py          # Step 7: JSON/CSV insights log
│   └── snapshot_store.py        # Save/load KPI snapshots (optional)
│
├── agents/                       # Agent layer (architecture naming); facade over agent/
│   ├── __init__.py               # run_agent, run_agent_with_steps
│   └── agent_brain.py            # run_agent(), run_agent_with_steps() → agent.run
│
├── tools/                        # Tools layer (architecture naming); wrappers over agent.tools
│   ├── __init__.py               # Re-exports search_documents, analyze_metrics, generate_chart, generate_qbr_report, list_s3_folder, load_s3_folder
│   ├── document_search.py       # search_documents
│   ├── data_analysis.py         # analyze_growth, compare_quarters, detect_decline
│   ├── chart_generator.py       # generate_chart
│   └── qbr_report_generator.py  # generate_ppt_report, generate_pdf_report (PDF stub)
│
├── services/                     # Services layer (architecture naming)
│   ├── __init__.py
│   ├── analytics_service.py     # compare_quarters, detect_growth, detect_decline (facade over qbr_agent.history_service)
│   └── insight_generator.py     # generate_insights (facade over qbr_agent.reasoning_adapter)
│
├── workers/                      # Worker entry points (architecture naming); for future Celery/SQS
│   ├── __init__.py
│   ├── ingestion_worker.py      # run(path) → parsers.ingestion_pipeline.run_ingestion
│   └── report_worker.py         # run(brand_id, quarter) → agent.tools.generate_qbr_report
│
├── models/                       # Models layer (architecture naming); re-exports
│   ├── __init__.py
│   ├── document_model.py        # ExtractedDocument (from parsers.schemas)
│   ├── metric_model.py         # Brand, KPIRecord, MetricDefinition, Period (from qbr_agent.models)
│   └── report_model.py         # DeckModel, SectionModel, SlideModel (from qbr_agent.models)
│
├── config/                       # YAML/JSON configuration
│   ├── field_mapping.yaml        # Raw → canonical field mapping for ingestion
│   ├── ai_config.yaml           # environment (dev/stage/production), reasoning_model (provider, model_id)
│   ├── baseline_kpis.yaml       # Baseline KPIs per segment
│   ├── qbr_outline.yaml         # QBR outline and slide types
│   └── insights_log_schema.json # Schema for insights log
│
├── assets/                       # Static assets for pipeline
│   └── qbr_master_template.potx  # PowerPoint master (required for deck generation)
│
├── data_store/                   # Runtime data (created by app)
│   ├── documents.json            # Index of ingested documents
│   ├── extracted/                # {doc_id}.json per document
│   └── chroma/                   # ChromaDB persistence (vector index)
│
├── uploads/                      # Uploaded files (created by app)
│   ├── {doc_id}/                 # One folder per document, original file
│   └── {brand_id}/{quarter}/     # Copies by brand/quarter for pipeline
│
├── outputs/                      # Pipeline outputs (created by pipeline)
│   ├── pptx/                     # Generated .pptx decks
│   ├── insights_logs/            # JSON and CSV insights logs
│   └── snapshots/                # KPI snapshots per brand/quarter (optional)
│
├── dashboard/                    # Streamlit dashboard (optional)
│   └── overview.py              # Template, ingestion, metrics, trends, execution
│
├── docs/                         # Documentation
│   ├── system-architecture.md    # Full system architecture diagram
│   ├── database-schema.md       # Schema for index, extracted, ChromaDB, outputs
│   ├── backend-folder-structure.md  # This file
│   ├── agent-tool-definitions.md # Tool definitions (LangGraph / CrewAI ready)
│   ├── workflow-seven-steps.md
│   ├── architecture-diagrams.md
│   └── ...
│
├── sample_data/                  # Sample input (optional)
│   └── BRAND123_2024Q4.csv
│
├── .env                          # API keys, optional AWS/S3 (not committed)
├── requirements.txt
└── README.md
```

---

## Dependency flow (high level)

- **app** → app.api (routers), app.dependencies, app.settings
- **app.api** → app.dependencies, parsers.ingestion_pipeline (upload), agent.run (ask), store.structured (documents), app.settings (report)
- **parsers.ingestion_pipeline** → parsers.parse_document, store.structured, store.vector_store, app.settings
- **agent** → agent.tools, store.structured, store.vector_store, store.s3_client, qbr_agent.pipeline (via tools)
- **agents** → agent.run (facade)
- **tools** → agent.tools (re-exports and wrappers)
- **services** → qbr_agent.history_service, qbr_agent.reasoning_adapter
- **workers** → parsers.ingestion_pipeline, agent.tools.generate_qbr_report
- **models** → parsers.schemas, qbr_agent.models
- **store** → app.settings (paths)
- **qbr_agent** → config/*, assets/*, optional store for snapshot/history
