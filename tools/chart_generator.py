"""Chart generator tool (architecture naming). Delegates to agent.tools.generate_chart."""
from __future__ import annotations

from agent.tools import generate_chart as _generate_chart


def generate_chart(data: dict):
    """Describe chart data for dashboards/reports."""
    return _generate_chart(data)
