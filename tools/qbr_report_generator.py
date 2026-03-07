"""QBR report generator tool (architecture naming). Delegates to agent.tools.generate_qbr_report."""
from __future__ import annotations

from agent.tools import generate_qbr_report as _generate_qbr_report


def generate_ppt_report(brand_id: str, quarter: str, input_path: str = "", output_dir: str = ""):
    """Generate QBR PowerPoint report for a brand and quarter."""
    return _generate_qbr_report(brand_id=brand_id, quarter=quarter, input_path=input_path, output_dir=output_dir)


def generate_pdf_report(brand_id: str, quarter: str, input_path: str = "", output_dir: str = ""):
    """Generate QBR report; currently returns PPT path (PDF not implemented)."""
    return _generate_qbr_report(brand_id=brand_id, quarter=quarter, input_path=input_path, output_dir=output_dir)
