"""Document parsers: CSV, Excel, PPT, PDF, TXT → ExtractedDocument."""
from pathlib import Path
from typing import Optional

from .schemas import ExtractedDocument
from .csv_parser import parse_csv
from .excel_parser import parse_excel
from .ppt_parser import parse_ppt
from .pdf_parser import parse_pdf
from .txt_parser import parse_txt


EXTENSIONS = {
    ".csv": "csv",
    ".xlsx": "excel",
    ".xls": "excel",
    ".pptx": "pptx",
    ".ppt": "pptx",
    ".pdf": "pdf",
    ".txt": "txt",
}


def get_parser(source_type: str):
    if source_type == "csv":
        return parse_csv
    if source_type in ("excel", "xlsx", "xls"):
        return parse_excel
    if source_type in ("pptx", "ppt"):
        return parse_ppt
    if source_type == "pdf":
        return parse_pdf
    if source_type == "txt":
        return parse_txt
    raise ValueError(f"Unknown source type: {source_type}")


def parse_document(path: Path, source_type: Optional[str] = None) -> ExtractedDocument:
    path = Path(path)
    if source_type is None:
        source_type = EXTENSIONS.get(path.suffix.lower(), "txt")
    parser = get_parser(source_type)
    return parser(path)
