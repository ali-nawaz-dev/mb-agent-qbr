"""Parse PDF: extract text and simple tables."""
from pathlib import Path

from .schemas import ExtractedDocument

try:
    import pdfplumber
    HAS_PDF = True
except ImportError:
    HAS_PDF = False


def parse_pdf(path: Path) -> ExtractedDocument:
    if not HAS_PDF:
        return ExtractedDocument(
            source_path=str(path),
            source_type="pdf",
            raw_text="[PDF parsing requires pdfplumber]",
        )
    text_parts = []
    tables = []
    with pdfplumber.open(path) as pdf:
        pages = pdf.pages
        for page in pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
            for table in page.extract_tables() or []:
                if table:
                    tables.append({"rows": table})
    raw = "\n".join(text_parts)[:50000]
    return ExtractedDocument(
        source_path=str(path),
        source_type="pdf",
        raw_text=raw,
        tables=tables,
        metadata={"page_count": len(pages)},
    )
