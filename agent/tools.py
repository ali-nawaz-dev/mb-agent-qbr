"""Agent tools: search_documents, analyze_metrics, generate_chart, generate_qbr_report, S3 list/load."""
from __future__ import annotations

import csv
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List

# Project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def search_documents(query: str, n_results: int = 10) -> List[Dict[str, Any]]:
    """Search uploaded documents by semantic similarity. Returns matching chunks with doc_id and text."""
    from store.vector_store import search_documents as _search
    return _search(query, n_results=n_results)


def analyze_metrics(brand_id: str = "", quarter: str = "", query: str = "") -> Dict[str, Any]:
    """Get aggregated metrics for a brand/quarter from the structured store, or summarize what's available."""
    from store.structured import get_metrics_for_brand_quarter, list_documents

    if brand_id and quarter:
        metrics = get_metrics_for_brand_quarter(brand_id, quarter)
        return {"brand_id": brand_id, "quarter": quarter, "metrics": metrics}
    docs = list_documents()
    # Return list of available (brand_id, quarter) and sample metrics
    by_bq = {}
    for d in docs:
        bid = d.get("brand_id") or "unknown"
        q = d.get("quarter") or "unknown"
        key = (bid, q)
        if key not in by_bq:
            by_bq[key] = []
        by_bq[key].append(d.get("original_filename", d.get("doc_id", "")))
    return {"available_brand_quarters": [{"brand_id": k[0], "quarter": k[1], "sources": v} for k, v in by_bq.items()], "query_hint": query or None}


def generate_chart(data: Dict[str, Any]) -> Dict[str, Any]:
    """Describe chart data for dashboards/reports. Returns a summary suitable for a chart (categories + series)."""
    metrics = data.get("metrics", data) if isinstance(data, dict) else {}
    if isinstance(metrics, dict):
        return {"type": "bar", "categories": list(metrics.keys()), "values": list(metrics.values()), "summary": f"{len(metrics)} metrics"}
    return {"type": "unknown", "summary": "No metric data provided"}


def generate_qbr_report(
    brand_id: str,
    quarter: str,
    input_path: str = "",
    output_dir: str = "",
) -> Dict[str, Any]:
    """
    Run the full QBR pipeline (seven steps) for a brand and quarter.
    If input_path is empty, uses the latest CSV/Excel from uploads or builds from stored metrics.
    """
    from qbr_agent.models import GenerationConfig
    from qbr_agent.pipeline import run_pipeline
    from app.settings import OUTPUTS_DIR, UPLOAD_DIR
    from app.template_resolver import resolve_master_template_path
    from store.structured import get_extracted, list_documents

    output_dir = output_dir or str(OUTPUTS_DIR)
    master = resolve_master_template_path()
    snapshot_dir = str(Path(output_dir) / "snapshots")

    # Resolve input: explicit path, or latest upload for this brand/quarter, or build from store
    input_path_resolved = None
    if input_path and Path(input_path).exists():
        input_path_resolved = Path(input_path)
    if not input_path_resolved:
        # Look for uploaded file: uploads/brand_id/quarter/*.csv or *.xlsx
        for ext in ("*.csv", "*.xlsx", "*.xls"):
            candidates = list((UPLOAD_DIR / brand_id / quarter).glob(ext)) if (UPLOAD_DIR / brand_id / quarter).exists() else []
            candidates += list(UPLOAD_DIR.glob(f"*{ext}"))
            if candidates:
                input_path_resolved = max(candidates, key=lambda p: p.stat().st_mtime)
                break
    if not input_path_resolved:
        # Build a minimal CSV from structured store and run pipeline on it
        docs = [d for d in list_documents() if d.get("brand_id") == brand_id and d.get("quarter") == quarter]
        if not docs:
            return {"error": f"No data found for brand_id={brand_id}, quarter={quarter}. Upload a CSV/Excel or add documents first."}
        doc = get_extracted(docs[0]["doc_id"])
        if not doc or not doc.get("metrics"):
            return {"error": "Stored document has no metrics."}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, newline="") as f:
            w = csv.writer(f)
            w.writerow(["brand_id", "brand_name", "period_label", "period_start_date", "period_end_date", "metric_id", "metric_name", "value"])
            for mid, val in doc["metrics"].items():
                w.writerow([brand_id, doc.get("brand_name", brand_id), quarter, "2024-01-01", "2024-03-31", mid, mid, val])
            input_path_resolved = Path(f.name)

    config = GenerationConfig(
        brand_id=brand_id,
        quarter=quarter,
        input_path=str(input_path_resolved),
        output_dir=output_dir,
        master_template_path=str(master),
        snapshot_dir=snapshot_dir,
    )
    try:
        run_pipeline(config)
    except SystemExit as e:
        return {"error": str(e), "brand_id": brand_id, "quarter": quarter}
    except Exception as e:
        return {"error": str(e), "brand_id": brand_id, "quarter": quarter}

    pptx_dir = Path(output_dir) / "pptx"
    deck_path = None
    if pptx_dir.exists():
        decks = list(pptx_dir.glob(f"{brand_id}_{quarter}_*.pptx"))
        if decks:
            deck_path = str(max(decks, key=lambda p: p.stat().st_mtime))
    # Register report for review/send workflow
    try:
        from store.report_state import set_report
        set_report(brand_id, quarter, status="pending_review", deck_path=deck_path)
    except Exception:
        pass
    report_id = None
    if deck_path:
        try:
            from store import report_review
            if report_review:
                report_id, _ = report_review.register_report(brand_id, quarter, deck_path)
        except Exception:
            pass
    out = {"brand_id": brand_id, "quarter": quarter, "deck_path": deck_path, "output_dir": output_dir, "status": "success"}
    if report_id is not None:
        out["report_id"] = report_id
    return out


def list_s3_folder(bucket: str, prefix: str = "") -> Dict[str, Any]:
    """
    List data files (CSV, Excel) in an S3 folder. Use to see what is available before loading.
    prefix is the folder path, e.g. 'reports/2024Q4' or 'data/'.
    """
    from store.s3_client import list_folder
    keys = list_folder(bucket, prefix.strip().strip("/"))
    return {"bucket": bucket, "prefix": prefix or "(root)", "files": [k[0] for k in keys], "count": len(keys)}


def load_s3_folder(bucket: str, prefix: str = "") -> Dict[str, Any]:
    """
    Load all CSV/Excel files from an S3 folder: download, parse, index for search and QBR reports.
    After this, you can call get_metrics or run_qbr_report for any brand_id/quarter found in the files.
    prefix is the folder path, e.g. 'reports/2024Q4'.
    """
    from store.s3_client import download_file, list_folder
    from parsers import parse_document
    from store.structured import save_extracted
    from store.vector_store import add_document as vector_add
    from app.settings import UPLOAD_DIR

    keys = list_folder(bucket, prefix.strip().strip("/"))
    if not keys:
        return {"bucket": bucket, "prefix": prefix, "loaded": [], "error": "No CSV/Excel files found or S3 access failed. Check bucket, prefix, and AWS credentials."}

    loaded = []
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for key, _ in keys:
            name = Path(key).name
            local = tmp / name
            if not download_file(bucket, key, local):
                continue
            try:
                extracted = parse_document(local)
            except Exception:
                continue
            doc_id = str(uuid.uuid4())
            extracted_dict = extracted.model_dump()
            extracted_dict["source_path"] = f"s3://{bucket}/{key}"
            save_extracted(doc_id, extracted_dict, name)
            text_for_vector = extracted.raw_text or " ".join(extracted.slides) or str(extracted.metrics)
            if text_for_vector:
                try:
                    vector_add(doc_id, text_for_vector, {"filename": name, "quarter": extracted.quarter, "brand_id": extracted.brand_id})
                except Exception:
                    pass
            if extracted.brand_id and extracted.quarter:
                by_bq = UPLOAD_DIR / extracted.brand_id / extracted.quarter
                by_bq.mkdir(parents=True, exist_ok=True)
                dest = by_bq / name
                if not dest.exists():
                    shutil.copy2(local, dest)
            loaded.append({"key": key, "doc_id": doc_id, "brand_id": extracted.brand_id, "quarter": extracted.quarter, "filename": name})

    return {"bucket": bucket, "prefix": prefix, "loaded": loaded, "count": len(loaded)}


def get_template_info() -> Dict[str, Any]:
    """Return where the master slide template comes from (local or S3). Use when user asks if we have a master slide for creating reports."""
    from app.template_resolver import get_template_info as _info
    return _info()
