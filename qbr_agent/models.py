from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel


class PeriodGranularity(str, Enum):
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class InsightType(str, Enum):
    TREND = "trend"
    ANOMALY = "anomaly"
    MILESTONE = "milestone"
    DEFINITION_CHANGE = "definition_change"
    DATA_QUALITY_ISSUE = "data_quality_issue"


class VisualElementType(str, Enum):
    CHART = "chart"
    TABLE = "table"
    TEXT = "text"


class Brand(BaseModel):
    brand_id: str
    name: str
    segment: Optional[str] = None
    metadata: Dict[str, Any] = {}


class MetricDefinition(BaseModel):
    metric_id: str
    name: str
    description: Optional[str] = None
    unit: Optional[str] = None
    category: Optional[str] = None
    is_baseline: bool = False
    priority: int = 0
    # Versioning / continuity
    definition_version: Optional[str] = None


class Period(BaseModel):
    label: str  # e.g. "2024Q4"
    start_date: date
    end_date: date
    granularity: PeriodGranularity


class KPIRecord(BaseModel):
    brand_id: str
    metric_id: str
    period: Period
    value: float
    dimensions: Dict[str, Any] = {}


class DataQualityIssue(BaseModel):
    brand_id: str
    metric_id: Optional[str]
    period_label: Optional[str]
    issue_type: str
    severity: str
    message: str
    details: Dict[str, Any] = {}


class Insight(BaseModel):
    brand_id: str
    quarter: str
    metric_id: str
    metric_name: str
    insight_type: InsightType
    summary_text: str
    supporting_values: Dict[str, Any]
    data_quality_issues: List[DataQualityIssue] = []
    slide_id: Optional[str] = None
    slide_title: Optional[str] = None
    section_name: Optional[str] = None
    visual_id: Optional[str] = None
    llm_prompt_id: Optional[str] = None
    llm_model_version: Optional[str] = None


class VisualElement(BaseModel):
    visual_id: str
    type: VisualElementType
    title: Optional[str] = None
    description: Optional[str] = None
    metric_ids: List[str] = []
    insights: List[Insight] = []
    # Data for charts/tables (already aggregated for rendering)
    data: Any = None


class SlideModel(BaseModel):
    slide_id: str
    title: str
    layout_key: str
    section_name: str
    visuals: List[VisualElement]
    notes: Optional[str] = None


class SectionModel(BaseModel):
    name: str
    order: int
    slides: List[SlideModel]


class DeckModel(BaseModel):
    brand: Brand
    quarter: str
    sections: List[SectionModel]
    executive_summary: List[Insight] = []


class GenerationConfig(BaseModel):
    brand_id: str
    quarter: str
    input_path: str
    output_dir: str
    master_template_path: str
    history_horizon_quarters: int = 4


@dataclass
class TrendComputationResult:
    metric_id: str
    series: Sequence[Tuple[str, float]]
    qoq_change: Optional[float]
    mom_changes: Sequence[Tuple[str, float]]
    spikes: Sequence[Tuple[str, float]]
    drops: Sequence[Tuple[str, float]]

