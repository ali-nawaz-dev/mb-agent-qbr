"""Normalized output schema for all document parsers."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ExtractedDocument(BaseModel):
    """Structured output from any parser: metrics, slides/text, quarter context."""
    source_path: str
    source_type: str  # csv, excel, pptx, pdf, txt
    quarter: Optional[str] = None
    brand_id: Optional[str] = None
    brand_name: Optional[str] = None
    metrics: Dict[str, float] = {}  # metric_id or name -> value
    slides: List[str] = []  # slide titles or text blocks
    raw_text: str = ""
    tables: List[Dict[str, Any]] = []  # list of {columns, rows}
    metadata: Dict[str, Any] = {}
