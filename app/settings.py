"""App settings: paths and config."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = DATA_DIR / "outputs"
DATA_STORE_DIR = DATA_DIR / "store"
VECTOR_DB_DIR = DATA_DIR / "store" / "chroma"

# Ensure dirs exist on first use
for d in (UPLOAD_DIR, OUTPUTS_DIR, DATA_STORE_DIR, VECTOR_DB_DIR):
    d.mkdir(parents=True, exist_ok=True)
