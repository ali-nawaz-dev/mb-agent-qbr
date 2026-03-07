"""Parse PPT/PPTX: slide titles and text bodies."""
from pathlib import Path

from pptx import Presentation

from .schemas import ExtractedDocument


def parse_ppt(path: Path) -> ExtractedDocument:
    prs = Presentation(path)
    slides = []
    raw_parts = []

    for i, slide in enumerate(prs.slides):
        slide_texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                t = shape.text.strip()
                if t:
                    slide_texts.append(t)
                    raw_parts.append(t)
        title = slide_texts[0] if slide_texts else f"Slide {i+1}"
        slides.append(title)
        if len(slide_texts) > 1:
            raw_parts.extend(slide_texts[1:])

    raw = "\n".join(raw_parts)[:50000]
    return ExtractedDocument(
        source_path=str(path),
        source_type="pptx",
        slides=slides,
        raw_text=raw,
        metadata={"slide_count": len(prs.slides)},
    )
