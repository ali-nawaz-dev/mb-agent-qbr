"""
Seven-step QBR workflow: INPUT → Steps 1–7 → OUTPUT.

See docs/workflow-seven-steps.md for task types (no AI, light AI, AI).
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from . import deck_assembler, history_service, insights_log, snapshot_store, trend_views
from .models import (
    Brand,
    DataQualityIssue,
    DeckModel,
    GenerationConfig,
    Insight,
    KPIRecord,
    SectionModel,
    SlideModel,
    VisualElement,
    VisualElementType,
)


_BASE_DIR = Path(__file__).resolve().parents[1]
_SNAPSHOT_DIR = _BASE_DIR / "data" / "outputs" / "snapshots"
_FIELD_MAPPING = _BASE_DIR / "config" / "field_mapping.yaml"


def _load_ai_config(base_dir: Path) -> dict:
    """Load AI config (environment, reasoning model)."""
    import yaml
    path = base_dir / "config" / "ai_config.yaml"
    if not path.exists():
        return {"environment": "production", "reasoning_model": {}}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# --- Step 1: Data ingestion & normalization (no AI) ---
def step1_ingest(
    brand_id: str,
    quarter: str,
    snapshot_dir: Optional[Path] = None,
) -> tuple:
    """
    Load KPI records from the ingestion snapshot for brand_id/quarter.

    The snapshot is written by parsers.ingestion_pipeline.run_ingestion()
    during file upload or S3 ingest — Step 1 never reads raw files.

    Returns (kpi_records, metric_definitions, dq_issues).
    Raises RuntimeError if no snapshot exists for this brand/quarter.
    """
    snap_dir = snapshot_dir or _SNAPSHOT_DIR
    snap = snapshot_store.load_snapshot(brand_id, quarter, snap_dir)
    if snap is None:
        raise RuntimeError(
            f"No ingestion snapshot found for brand={brand_id!r} quarter={quarter!r}. "
            f"Ingest the data first via POST /upload or POST /ingest/s3."
        )
    kpi_records = snapshot_store.snapshot_to_kpi_records(snap)
    if not kpi_records:
        raise RuntimeError(
            f"Snapshot for {brand_id}/{quarter} exists but contains no KPI records. "
            "Re-ingest the source file."
        )
    # Rebuild minimal metric definitions from records
    seen: dict = {}
    for r in kpi_records:
        if r.metric_id not in seen:
            from .models import MetricDefinition
            seen[r.metric_id] = MetricDefinition(metric_id=r.metric_id, name=r.metric_id)
    return kpi_records, list(seen.values()), []


# --- Step 2: Data quality checks (light AI) ---
def step2_data_quality_interpretation(
    dq_issues: List[DataQualityIssue],
    brand_id: str,
    quarter: str,
    ai_config: dict,
) -> List[DataQualityIssue]:
    """
    Statistical issues are already in dq_issues.
    Light AI interprets what each means (e.g. seasonality vs real signal) and adds plain-language flag.
    Stub: until AI is wired, return issues with interpretation set to a placeholder.
    """
    # TODO: call AI to interpret each issue; for now pass through
    for issue in dq_issues:
        if not hasattr(issue, "interpretation"):
            pass  # model may not have field yet
    return dq_issues


# --- Step 3: Metric selection & insight generation (AI — core task) ---
def step3_metric_selection_and_insights(
    brand: Brand,
    quarter: str,
    metric_name_map: dict,
    trends: list,
    trend_views_list: list,
    ai_config: dict,
) -> List[Insight]:
    """
    LLM selects 5–7 impactful metrics and produces 'why it matters' per metric.
    Uses reasoning_adapter (OpenAI, Anthropic, or Bedrock per config). Raises if no API key is set.
    """
    try:
        from . import reasoning_adapter
        return reasoning_adapter.select_metrics_and_generate_insights(
            brand=brand,
            quarter=quarter,
            metric_name_map=metric_name_map,
            trends=trends,
            trend_views=trend_views_list,
            ai_config=ai_config,
        )
    except ImportError:
        raise RuntimeError(
            "Step 3 (metric selection & insight generation) requires the reasoning adapter. "
            "Configure config/ai_config.yaml and implement qbr_agent.reasoning_adapter. "
            "See docs/workflow-seven-steps.md."
        )


# --- Step 4: Historical comparison & trend analysis (AI + engineering) ---
def step4_trend_analysis(
    kpis: List[KPIRecord],
    snapshot_dir_path: Optional[Path],
    brand_id: str,
    quarter: str,
    history_horizon: int,
    metric_name_map: dict,
    ai_config: dict,
):
    """Engineering: QoQ/MoM. AI: interpret trends, callouts, continuity, definition-change flags. Stub uses existing trend_views."""
    kpis_for_trends = list(kpis)
    if snapshot_dir_path:
        historical = snapshot_store.load_historical_snapshots(
            brand_id, quarter, snapshot_dir_path, horizon_quarters=history_horizon
        )
        for snap in historical:
            kpis_for_trends.extend(snapshot_store.snapshot_to_kpi_records(snap))
    trends = history_service.compute_trends(kpis_for_trends)
    prior_quarter_label = None
    if snapshot_dir_path:
        available = snapshot_store.list_quarters_available(brand_id, snapshot_dir_path)
        prior_quarters = [q for q in available if q != quarter]
        if prior_quarters:
            prior_quarter_label = prior_quarters[0]
    trend_views_list = trend_views.build_trend_views(
        trends, metric_name_map, quarter, prior_quarter_label=prior_quarter_label
    )
    # TODO: AI layer enriches callouts, continuity, definition-change; for now use trend_views as-is
    return trends, trend_views_list


# --- Step 5: Narrative drafting (AI) ---
def step5_narrative_drafting(
    insights: List[Insight],
    trend_views_list: list,
    brand: Brand,
    quarter: str,
    ai_config: dict,
) -> List[Insight]:
    """
    LLM converts structured insights into polished prose (exec summary, slide commentary, callouts).
    Stub: return insights as-is until AI is wired.
    """
    # TODO: call LLM to polish narrative; for now pass through
    return insights


# --- Step 6: PPTX assembly (no AI) ---
def step6_pptx_assembly(deck: DeckModel, output_path: Path, master_template_path: Path) -> None:
    """Deterministic: charts, tables, narrative into design master."""
    deck_assembler.assemble_pptx(deck, output_path, master_template_path)


# --- Step 7: Insights log generation (no AI) ---
def step7_insights_log(
    brand_id: str,
    quarter: str,
    insights: List[Insight],
    trend_views_list: list,
    log_json_path: Path,
    log_csv_path: Path,
) -> None:
    """Structured JSON/CSV from Steps 3–5 outputs. Logging is key."""
    insights_log.write_insights_json(
        brand_id, quarter, insights, log_json_path,
        trend_views=[v.model_dump() if hasattr(v, "model_dump") else v for v in trend_views_list],
    )
    insights_log.write_insights_csv(insights, log_csv_path)


def run_pipeline(config: GenerationConfig) -> None:
    """Execute the seven-step workflow. See docs/workflow-seven-steps.md."""
    base_dir = _BASE_DIR
    ai_config = _load_ai_config(base_dir)

    # Step 1 — Load KPI records from snapshot (written during ingest)
    snapshot_dir_path = Path(config.snapshot_dir) if config.snapshot_dir else _SNAPSHOT_DIR
    kpis, metric_defs, dq_issues = step1_ingest(
        brand_id=config.brand_id,
        quarter=config.quarter,
        snapshot_dir=snapshot_dir_path,
    )
    if not kpis:
        raise RuntimeError("No KPI records in snapshot; re-ingest the data first.")

    brand_id = kpis[0].brand_id
    brand = Brand(brand_id=brand_id, name=brand_id)
    metric_name_map = {m.metric_id: m.name for m in metric_defs}

    # Step 2 — Data quality checks (light AI)
    dq_issues = step2_data_quality_interpretation(dq_issues, brand_id, config.quarter, ai_config)

    # Step 4 (engineering part) — historical + trend computation
    trends, trend_views_list = step4_trend_analysis(
        kpis,
        snapshot_dir_path,
        brand_id,
        config.quarter,
        config.history_horizon_quarters,
        metric_name_map,
        ai_config,
    )

    # Step 3 — Metric selection & insight generation (AI — core task)
    insights = step3_metric_selection_and_insights(
        brand, config.quarter, metric_name_map, trends, trend_views_list, ai_config
    )

    # Step 5 — Narrative drafting (AI)
    insights = step5_narrative_drafting(insights, trend_views_list, brand, config.quarter, ai_config)

    # Build deck model for Step 6
    exec_summary_insights = insights[:5]
    sections: List[SectionModel] = []
    sections.append(
        SectionModel(
            name="Executive Summary",
            order=1,
            slides=[
                SlideModel(
                    slide_id="exec_summary",
                    title="Executive Summary",
                    layout_key="TITLE_AND_CONTENT",
                    section_name="Executive Summary",
                    visuals=[
                        VisualElement(
                            visual_id="exec_summary_text",
                            type=VisualElementType.TEXT,
                            description="\n".join(i.summary_text for i in exec_summary_insights),
                            metric_ids=[i.metric_id for i in exec_summary_insights],
                            insights=exec_summary_insights,
                        )
                    ],
                )
            ],
        )
    )
    latest_by_metric = {}
    for t in trends:
        if t.series:
            latest_by_metric[t.metric_id] = (t.series[-1][0], t.series[-1][1])
    table_rows = [
        {"Metric": metric_name_map.get(mid, mid), "Period": label, "Value": value}
        for mid, (label, value) in latest_by_metric.items()
    ]
    sections.append(
        SectionModel(
            name="Performance Overview",
            order=2,
            slides=[
                SlideModel(
                    slide_id="perf_overview_kpis",
                    title="Performance Overview – Baseline KPIs",
                    layout_key="TITLE_AND_CONTENT",
                    section_name="Performance Overview",
                    visuals=[
                        VisualElement(
                            visual_id="baseline_table",
                            type=VisualElementType.TABLE,
                            metric_ids=list(latest_by_metric.keys()),
                            insights=insights,
                            data={"rows": table_rows},
                        )
                    ],
                )
            ],
        )
    )
    categories = [lbl for (lbl, _) in (trends[0].series if trends else [])]
    series_data = [{"name": metric_name_map.get(t.metric_id, t.metric_id), "values": [v for (_, v) in t.series]} for t in trends]
    sections.append(
        SectionModel(
            name="Trends & Insights",
            order=3,
            slides=[
                SlideModel(
                    slide_id="trends_chart",
                    title="Key Trends",
                    layout_key="TITLE_AND_CONTENT",
                    section_name="Trends & Insights",
                    visuals=[
                        VisualElement(
                            visual_id="trends_chart",
                            type=VisualElementType.CHART,
                            metric_ids=[t.metric_id for t in trends],
                            insights=insights,
                            data={"categories": categories, "series": series_data},
                        )
                    ],
                )
            ],
        )
    )
    deck = DeckModel(brand=brand, quarter=config.quarter, sections=sections, executive_summary=exec_summary_insights)

    # Step 6 — PPTX assembly (no AI)
    output_dir = Path(config.output_dir)
    pptx_path = output_dir / "pptx" / f"{brand_id}_{config.quarter}_QBR.pptx"
    pptx_path.parent.mkdir(parents=True, exist_ok=True)
    step6_pptx_assembly(deck, pptx_path, Path(config.master_template_path))

    # Step 7 — Insights log generation (no AI)
    log_dir = output_dir / "insights_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    step7_insights_log(
        brand_id, config.quarter, insights, trend_views_list,
        log_dir / f"{brand_id}_{config.quarter}_insights.json",
        log_dir / f"{brand_id}_{config.quarter}_insights.csv",
    )

    print(f"Wrote deck to {pptx_path}")
    print(f"Wrote insights log to {log_dir}")
