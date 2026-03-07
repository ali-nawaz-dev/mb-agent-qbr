"""Data analysis tool (architecture naming). Delegates to agent.tools.analyze_metrics."""
from __future__ import annotations

from agent.tools import analyze_metrics


def analyze_growth(data: dict | None = None, brand_id: str = "", quarter: str = ""):
    """Get metrics for a brand/quarter; can be used for growth analysis."""
    return analyze_metrics(brand_id=brand_id, quarter=quarter, query=(data.get("query", "") if data else ""))


def compare_quarters(brand_id: str = "", quarter: str = ""):
    """List available brand/quarters or get metrics for comparison."""
    return analyze_metrics(brand_id=brand_id, quarter=quarter)


def detect_decline(brand_id: str = "", quarter: str = ""):
    """Get metrics for a brand/quarter to support decline detection."""
    return analyze_metrics(brand_id=brand_id, quarter=quarter)
