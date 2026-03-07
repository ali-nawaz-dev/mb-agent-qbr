"""
Tools layer (architecture naming). Re-exports and thin wrappers over agent.tools.
"""
from __future__ import annotations

from agent import tools as agent_tools

# Re-export for architecture naming
search_documents = agent_tools.search_documents
analyze_metrics = agent_tools.analyze_metrics
generate_chart = agent_tools.generate_chart
generate_qbr_report = agent_tools.generate_qbr_report
list_s3_folder = agent_tools.list_s3_folder
load_s3_folder = agent_tools.load_s3_folder

__all__ = [
    "search_documents",
    "analyze_metrics",
    "generate_chart",
    "generate_qbr_report",
    "list_s3_folder",
    "load_s3_folder",
]
