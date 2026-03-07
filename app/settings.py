"""App settings: paths and config."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
UPLOAD_DIR = PROJECT_ROOT / "uploads"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
DATA_STORE_DIR = PROJECT_ROOT / "data_store"
VECTOR_DB_DIR = PROJECT_ROOT / "data_store" / "chroma"

# Ensure dirs exist on first use
for d in (UPLOAD_DIR, OUTPUTS_DIR, DATA_STORE_DIR, VECTOR_DB_DIR):
    d.mkdir(parents=True, exist_ok=True)
