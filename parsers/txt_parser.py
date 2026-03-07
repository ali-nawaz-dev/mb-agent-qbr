"""Parse plain text file."""
from pathlib import Path

from .schemas import ExtractedDocument


def parse_txt(path: Path) -> ExtractedDocument:
    raw = path.read_text(encoding="utf-8", errors="replace")[:50000]
    return ExtractedDocument(
        source_path=str(path),
        source_type="txt",
        raw_text=raw,
    )
