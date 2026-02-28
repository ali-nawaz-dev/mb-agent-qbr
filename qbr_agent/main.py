from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

from . import deck_assembler, history_service, ingest, insights_log, narrative_prompts
from .models import (
    Brand,
    DeckModel,
    GenerationConfig,
    KPIRecord,
    SectionModel,
    SlideModel,
    VisualElement,
    VisualElementType,
)
from . import snapshot_store
from . import trend_views


def generate_qbr_for_brand(config: GenerationConfig) -> None:
    base_dir = Path(__file__).resolve().parents[1]
    field_mapping_path = base_dir / "config" / "field_mapping.yaml"

    kpis, metric_defs, dq_issues = ingest.ingest_quarterly_file(
        input_path=Path(config.input_path),
        field_mapping_path=field_mapping_path,
    )

    if not kpis:
        raise SystemExit("No KPI records ingested; cannot generate QBR.")

    first_brand_id = kpis[0].brand_id
    brand = Brand(brand_id=first_brand_id, name=first_brand_id)

    # Merge with historical KPI snapshots (prior QBRs) when snapshot_dir is set
    kpis_for_trends: List[KPIRecord] = list(kpis)
    snapshot_dir_path: Path | None = None
    if config.snapshot_dir:
        snapshot_dir_path = Path(config.snapshot_dir)
        historical = snapshot_store.load_historical_snapshots(
            first_brand_id,
            config.quarter,
            snapshot_dir_path,
            horizon_quarters=config.history_horizon_quarters,
        )
        for snap in historical:
            kpis_for_trends.extend(snapshot_store.snapshot_to_kpi_records(snap))

    trends = history_service.compute_trends(kpis_for_trends)
    metric_name_map = {m.metric_id: m.name for m in metric_defs}

    # Prior quarter label for QoQ context (from available snapshots or derived)
    prior_quarter_label: str | None = None
    if config.snapshot_dir and snapshot_dir_path:
        available = snapshot_store.list_quarters_available(first_brand_id, snapshot_dir_path)
        prior_quarters = [q for q in available if q != config.quarter]
        if prior_quarters:
            prior_quarter_label = prior_quarters[0]

    trend_views_list = trend_views.build_trend_views(
        trends,
        metric_name_map,
        config.quarter,
        prior_quarter_label=prior_quarter_label,
    )

    insights = narrative_prompts.generate_insights_for_trends(
        brand=brand,
        quarter=config.quarter,
        metric_name_map=metric_name_map,
        trends=trends,
    )

    # Map insights into a simple deck model aligned with qbr_outline.yaml
    sections: List[SectionModel] = []

    # Executive summary: use top few insights
    exec_summary_insights = insights[:5]
    exec_visual = VisualElement(
        visual_id="exec_summary_text",
        type=VisualElementType.TEXT,
        description="\n".join(i.summary_text for i in exec_summary_insights),
        metric_ids=[i.metric_id for i in exec_summary_insights],
        insights=exec_summary_insights,
    )
    exec_slide = SlideModel(
        slide_id="exec_summary",
        title="Executive Summary",
        layout_key="TITLE_AND_CONTENT",
        section_name="Executive Summary",
        visuals=[exec_visual],
    )
    sections.append(
        SectionModel(
            name="Executive Summary",
            order=1,
            slides=[exec_slide],
        )
    )

    # Baseline KPI overview as a table
    # Use latest value per metric
    latest_by_metric = {}
    for t in trends:
        if not t.series:
            continue
        label, value = t.series[-1]
        latest_by_metric[t.metric_id] = (label, value)

    table_rows = []
    for metric_id, (label, value) in latest_by_metric.items():
        table_rows.append(
            {
                "Metric": metric_name_map.get(metric_id, metric_id),
                "Period": label,
                "Value": value,
            }
        )

    baseline_visual = VisualElement(
        visual_id="baseline_table",
        type=VisualElementType.TABLE,
        description=None,
        metric_ids=list(latest_by_metric.keys()),
        insights=insights,
        data={"rows": table_rows},
    )
    baseline_slide = SlideModel(
        slide_id="perf_overview_kpis",
        title="Performance Overview – Baseline KPIs",
        layout_key="TITLE_AND_CONTENT",
        section_name="Performance Overview",
        visuals=[baseline_visual],
    )
    sections.append(
        SectionModel(
            name="Performance Overview",
            order=2,
            slides=[baseline_slide],
        )
    )

    # Simple trends chart: one combined chart for all metrics
    categories = [label for (label, _) in (trends[0].series if trends else [])]
    series_data = []
    for t in trends:
        series_data.append(
            {
                "name": metric_name_map.get(t.metric_id, t.metric_id),
                "values": [v for (_, v) in t.series],
            }
        )

    trends_visual = VisualElement(
        visual_id="trends_chart",
        type=VisualElementType.CHART,
        metric_ids=[t.metric_id for t in trends],
        insights=insights,
        data={"categories": categories, "series": series_data},
    )
    trends_slide = SlideModel(
        slide_id="trends_top_positive",
        title="Key Trends",
        layout_key="TITLE_AND_CONTENT",
        section_name="Trends & Insights",
        visuals=[trends_visual],
    )
    sections.append(
        SectionModel(
            name="Trends & Insights",
            order=3,
            slides=[trends_slide],
        )
    )

    deck = DeckModel(
        brand=brand,
        quarter=config.quarter,
        sections=sections,
        executive_summary=exec_summary_insights,
    )

    output_dir = Path(config.output_dir)
    pptx_path = output_dir / "pptx" / f"{brand.brand_id}_{config.quarter}_QBR.pptx"
    log_json_path = output_dir / "insights_logs" / f"{brand.brand_id}_{config.quarter}_insights.json"
    log_csv_path = output_dir / "insights_logs" / f"{brand.brand_id}_{config.quarter}_insights.csv"

    master_template = Path(config.master_template_path)

    deck_assembler.assemble_pptx(deck, pptx_path, master_template)
    insights_log.write_insights_json(
        brand.brand_id,
        config.quarter,
        insights,
        log_json_path,
        trend_views=[v.model_dump() for v in trend_views_list],
    )
    insights_log.write_insights_csv(insights, log_csv_path)

    if config.snapshot_dir and snapshot_dir_path:
        snapshot_store.save_snapshot(
            brand.brand_id,
            config.quarter,
            kpis,
            snapshot_dir_path,
        )
        print(f"Saved KPI snapshot for {brand.brand_id} {config.quarter}")

    print(f"Wrote deck to {pptx_path}")
    print(f"Wrote insights log (JSON) to {log_json_path}")
    print(f"Wrote insights log (CSV) to {log_csv_path}")


def _parse_args() -> GenerationConfig:
    parser = argparse.ArgumentParser(description="Generate a QBR deck for a brand.")
    parser.add_argument("--brand-id", required=True, help="Brand identifier")
    parser.add_argument("--quarter", required=True, help="Quarter label, e.g. 2024Q4")
    parser.add_argument(
        "--input",
        required=True,
        help="Path to the quarterly data file (CSV) for this brand",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Base output directory for decks and logs",
    )
    parser.add_argument(
        "--master-template-path",
        default="assets/qbr_master_template.potx",
        help="Path to the MB-approved PowerPoint master template",
    )
    parser.add_argument(
        "--snapshot-dir",
        default=None,
        help="Directory for KPI snapshots (enables load/save of prior-quarter data for QoQ trends)",
    )
    parser.add_argument(
        "--history-horizon",
        type=int,
        default=4,
        help="Number of prior quarters to load from snapshot store (default: 4)",
    )
    args = parser.parse_args()
    return GenerationConfig(
        brand_id=args.brand_id,
        quarter=args.quarter,
        input_path=args.input,
        output_dir=args.output_dir,
        master_template_path=args.master_template_path,
        snapshot_dir=args.snapshot_dir,
        history_horizon_quarters=args.history_horizon,
    )


def main() -> None:
    config = _parse_args()
    generate_qbr_for_brand(config)


if __name__ == "__main__":
    main()

