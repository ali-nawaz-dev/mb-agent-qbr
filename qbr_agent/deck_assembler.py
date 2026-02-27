from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Optional

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches

from .models import DeckModel, Insight, SectionModel, SlideModel, VisualElement, VisualElementType


def _load_presentation(master_template_path: Path) -> Presentation:
    if master_template_path.exists():
        return Presentation(str(master_template_path))
    # Fallback to default template so the system is runnable even
    # before the MB-approved master is in place.
    return Presentation()


def _layout_by_key(prs: Presentation) -> Dict[str, int]:
    """
    Simple mapping between logical layout keys and slide layout indices.

    In a real deployment you may want to inspect the master and associate
    by name instead of index.
    """
    layout_map: Dict[str, int] = {}
    for idx, layout in enumerate(prs.slide_layouts):
        name = layout.name.upper().replace(" ", "_")
        layout_map.setdefault(name, idx)
    # Provide some generic aliases
    if "TITLE_AND_CONTENT" in layout_map:
        layout_map.setdefault("TITLE_AND_CONTENT", layout_map["TITLE_AND_CONTENT"])
    if "TITLE_SLIDE" in layout_map:
        layout_map.setdefault("TITLE_SLIDE", layout_map["TITLE_SLIDE"])
    return layout_map


def _add_text_block(placeholder, text: str) -> None:
    placeholder.text = text


def _add_table_from_visual(placeholder, visual: VisualElement) -> None:
    data = visual.data or {}
    rows = data.get("rows", [])
    if not rows:
        return
    # Assume rows is list of dicts with same keys
    headers = list(rows[0].keys())
    row_count = len(rows) + 1
    col_count = len(headers)
    # Some placeholders do not support insert_table; instead, add a table
    # directly to the slide, using the placeholder's position and size.
    slide = placeholder.part.slide
    table_shape = slide.shapes.add_table(
        rows=row_count,
        cols=col_count,
        left=placeholder.left,
        top=placeholder.top,
        width=placeholder.width,
        height=placeholder.height,
    )
    table = table_shape.table
    for j, h in enumerate(headers):
        table.cell(0, j).text = str(h)
    for i, row in enumerate(rows, start=1):
        for j, h in enumerate(headers):
            table.cell(i, j).text = str(row.get(h, ""))


def _add_chart_from_visual(placeholder, visual: VisualElement) -> None:
    data = visual.data or {}
    categories = data.get("categories", [])
    series = data.get("series", [])
    if not categories or not series:
        return

    chart_data = CategoryChartData()
    chart_data.categories = categories
    for s in series:
        chart_data.add_series(s.get("name", ""), s.get("values", []))

    x, y, cx, cy = Inches(1), Inches(1.5), Inches(8), Inches(4.5)
    placeholder_part = placeholder.part
    # Use slide shapes.add_chart anchored roughly where the placeholder is.
    placeholder_part.slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, x, y, cx, cy, chart_data
    )


def _render_visual(placeholder, visual: VisualElement) -> None:
    if visual.type == VisualElementType.TEXT:
        _add_text_block(placeholder, visual.description or "")
    elif visual.type == VisualElementType.TABLE:
        _add_table_from_visual(placeholder, visual)
    elif visual.type == VisualElementType.CHART:
        _add_chart_from_visual(placeholder, visual)


def _render_slide(prs, layout_map: Dict[str, int], slide_model: SlideModel) -> None:
    layout_idx = layout_map.get(slide_model.layout_key, 0)
    slide_layout = prs.slide_layouts[layout_idx]
    slide = prs.slides.add_slide(slide_layout)

    # Best-effort mapping: assume placeholders[0] is title and [1] is body
    if slide.shapes.title:
        slide.shapes.title.text = slide_model.title

    body_placeholder = None
    for ph in slide.placeholders:
        if ph.is_placeholder and ph.placeholder_format.type not in (1,):  # 1 is TITLE
            body_placeholder = ph
            break

    if not body_placeholder:
        return

    if not slide_model.visuals:
        return

    # For now, render only the first visual into the main placeholder.
    _render_visual(body_placeholder, slide_model.visuals[0])


def assemble_pptx(deck: DeckModel, output_path: Path, master_template_path: Path) -> None:
    prs = _load_presentation(master_template_path)
    layout_map = _layout_by_key(prs)

    # Optional cover slide
    if prs.slide_layouts:
        cover_layout = prs.slide_layouts[0]
        cover_slide = prs.slides.add_slide(cover_layout)
        if cover_slide.shapes.title:
            cover_slide.shapes.title.text = f"{deck.brand.name} – QBR {deck.quarter}"

    for section in sorted(deck.sections, key=lambda s: s.order):
        for slide_model in section.slides:
            _render_slide(prs, layout_map, slide_model)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))

