"""
Insight generator service (architecture naming). Facade over qbr_agent.reasoning_adapter.
Full pipeline runs via qbr_agent.pipeline; this exposes generate_insights for reuse.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from qbr_agent.models import Brand, Insight
from qbr_agent.reasoning_adapter import select_metrics_and_generate_insights as _generate_insights


def generate_insights(
    brand: Brand,
    quarter: str,
    metric_name_map: Dict[str, str],
    trend_views: List[Any],
    ai_config: Dict[str, Any] | None = None,
) -> List[Insight]:
    """Generate insights (metric selection + 'why it matters') for a brand/quarter. Uses config/ai_config.yaml if ai_config not provided."""
    if ai_config is None:
        import yaml
        base = Path(__file__).resolve().parents[1]
        cfg_path = base / "config" / "ai_config.yaml"
        ai_config = {}
        if cfg_path.exists():
            with open(cfg_path, "r", encoding="utf-8") as f:
                ai_config = yaml.safe_load(f) or {}
    trends = []
    return _generate_insights(brand, quarter, metric_name_map, trends, trend_views, ai_config)
