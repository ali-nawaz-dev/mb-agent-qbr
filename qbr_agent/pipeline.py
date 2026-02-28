"""
Seven-step QBR workflow: INPUT → Steps 1–7 → OUTPUT.

See docs/workflow-seven-steps.md for task types (no AI, light AI, AI).
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from . import deck_assembler, history_service, ingest, insights_log, snapshot_store, trend_views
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


def _load_ai_config(base_dir: Path) -> dict:
    """Load AI config (environment, reasoning model)."""
    import yaml
    path = base_dir / "config" / "ai_config.yaml"
    if not path.exists():
        return {"environment": "dev", "reasoning_model": {}}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# --- Step 1: Data ingestion & normalization (no AI) ---
def step1_ingest(input_path: Path, field_mapping_path: Path):
    """Field mapping, schema normalization, deduplication, type casting."""
    return ingest.ingest_quarterly_file(
        input_path=input_path,
        field_mapping_path=field_mapping_path,
    )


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
    Uses reasoning_adapter (OpenAI, Anthropic, or Bedrock per config). In dev with no API key, uses template fallback.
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
    base_dir = Path(__file__).resolve().parents[1]
    field_mapping_path = base_dir / "config" / "field_mapping.yaml"
    ai_config = _load_ai_config(base_dir)

    input_path = Path(config.input_path)
    # Support "select from folder": if path is a dir, pick latest CSV/JSON/Excel
    if input_path.is_dir():
        candidates = list(input_path.glob("*.csv")) + list(input_path.glob("*.json")) + list(input_path.glob("*.xlsx"))
        if not candidates:
            raise SystemExit(f"No CSV/JSON/Excel found in folder: {input_path}")
        input_path = max(candidates, key=lambda p: p.stat().st_mtime)

    # Step 1 — Data ingestion & normalization (no AI)
    kpis, metric_defs, dq_issues = step1_ingest(input_path, field_mapping_path)
    if not kpis:
        raise SystemExit("No KPI records ingested; cannot generate QBR.")

    brand_id = kpis[0].brand_id
    brand = Brand(brand_id=brand_id, name=brand_id)
    metric_name_map = {m.metric_id: m.name for m in metric_defs}

    # Step 2 — Data quality checks (light AI)
    dq_issues = step2_data_quality_interpretation(dq_issues, brand_id, config.quarter, ai_config)

    # Step 4 (engineering part) — historical + trend computation
    snapshot_dir_path = Path(config.snapshot_dir) if config.snapshot_dir else None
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

    if config.snapshot_dir and snapshot_dir_path:
        snapshot_store.save_snapshot(brand_id, config.quarter, kpis, snapshot_dir_path)
        print(f"Saved KPI snapshot for {brand_id} {config.quarter}")

    print(f"Wrote deck to {pptx_path}")
    print(f"Wrote insights log to {log_dir}")
