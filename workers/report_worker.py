"""
Report worker (architecture naming). Run QBR pipeline for a brand/quarter; can be invoked by a queue in production.
Current: synchronous; same logic as run_qbr_report tool.
"""
from __future__ import annotations

from typing import Any, Dict

from agent.tools import generate_qbr_report


def run(brand_id: str, quarter: str, input_path: str = "", output_dir: str = "") -> Dict[str, Any]:
    """Run the full QBR pipeline for brand_id and quarter. Returns dict with deck_path, status, or error."""
    return generate_qbr_report(
        brand_id=brand_id,
        quarter=quarter,
        input_path=input_path,
        output_dir=output_dir,
    )
