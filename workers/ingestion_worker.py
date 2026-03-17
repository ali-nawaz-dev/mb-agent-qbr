"""
Ingestion worker — queue-ready entry point for file and S3 ingestion.

Can be invoked by:
  - Celery / SQS task queue (production)
  - Direct Python call (current synchronous mode)
  - CLI: python -m workers.ingestion_worker --s3-bucket my-bucket --s3-prefix reports/

Supports two source modes:
  1. Local file path  — file already on disk (from HTTP upload flow)
  2. S3 source        — bucket + key; worker downloads to temp dir, then ingests

Both paths call parsers.ingestion_pipeline.run_ingestion() — no duplicate logic.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from parsers.ingestion_pipeline import IngestionResult, run_ingestion


# ---------------------------------------------------------------------------
# Single-file ingestion
# ---------------------------------------------------------------------------

def ingest_file(
    file_path: str | Path,
    doc_id: Optional[str] = None,
    original_filename: Optional[str] = None,
    quarter_override: Optional[str] = None,
    brand_id_override: Optional[str] = None,
) -> IngestionResult:
    """
    Ingest a file that already exists on disk.
    Raises FileNotFoundError if the path does not exist.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return run_ingestion(
        path=path,
        doc_id=doc_id or str(uuid.uuid4()),
        original_filename=original_filename or path.name,
        quarter_override=quarter_override,
        brand_id_override=brand_id_override,
    )


def ingest_s3_key(
    bucket: str,
    key: str,
    doc_id: Optional[str] = None,
    quarter_override: Optional[str] = None,
    brand_id_override: Optional[str] = None,
) -> IngestionResult:
    """
    Download a single S3 object and ingest it.
    Raises RuntimeError on S3 access failure (credentials, key not found, etc.).
    """
    from store.s3_client import download_file

    name = Path(key).name
    with tempfile.TemporaryDirectory() as tmpdir:
        local = Path(tmpdir) / name
        download_file(bucket, key, local)  # raises on failure
        return run_ingestion(
            path=local,
            doc_id=doc_id or str(uuid.uuid4()),
            original_filename=name,
            s3_source=f"s3://{bucket}/{key}",
            quarter_override=quarter_override,
            brand_id_override=brand_id_override,
        )


# ---------------------------------------------------------------------------
# Folder / prefix ingestion
# ---------------------------------------------------------------------------

class FolderIngestionResult:
    """Summary of a folder-level ingestion run."""

    def __init__(self) -> None:
        self.succeeded: List[IngestionResult] = []
        self.failed: List[Dict[str, Any]] = []

    @property
    def total(self) -> int:
        return len(self.succeeded) + len(self.failed)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "succeeded": len(self.succeeded),
            "failed": len(self.failed),
            "loaded": [
                {
                    "doc_id": r.doc_id,
                    "filename": r.filename,
                    "brand_id": r.brand_id,
                    "quarter": r.quarter,
                    "kpi_count": r.kpi_count,
                    "dq_issue_count": len(r.dq_issues),
                }
                for r in self.succeeded
            ],
            "errors": self.failed,
        }


def ingest_s3_folder(
    bucket: str,
    prefix: str = "",
    quarter_override: Optional[str] = None,
    brand_id_override: Optional[str] = None,
) -> FolderIngestionResult:
    """
    Download and ingest all CSV/Excel files under s3://bucket/prefix.
    Raises RuntimeError if S3 listing fails (bad credentials, wrong bucket).
    Per-file errors are collected in result.failed — they do not abort the run.
    """
    from store.s3_client import download_file, list_folder

    keys = list_folder(bucket, prefix.strip("/"))  # raises on failure

    result = FolderIngestionResult()
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for key, _ in keys:
            name = Path(key).name
            local = tmp / name
            try:
                download_file(bucket, key, local)
                ingested = run_ingestion(
                    path=local,
                    doc_id=str(uuid.uuid4()),
                    original_filename=name,
                    s3_source=f"s3://{bucket}/{key}",
                    quarter_override=quarter_override,
                    brand_id_override=brand_id_override,
                )
                result.succeeded.append(ingested)
            except Exception as exc:
                result.failed.append({"key": key, "error": str(exc)})

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _cli() -> None:
    parser = argparse.ArgumentParser(
        description="QBR Creator — Ingestion Worker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Ingest all files under an S3 prefix
  python -m workers.ingestion_worker --s3-bucket my-qbr-data --s3-prefix reports/2024Q4/

  # Ingest a single S3 key
  python -m workers.ingestion_worker --s3-bucket my-qbr-data --s3-key reports/BRAND123_2024Q4.csv

  # Ingest a local file (already on disk)
  python -m workers.ingestion_worker --file /path/to/data.csv

All three modes write to the same structured store + vector store + KPI snapshot.
""",
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", metavar="PATH", help="Local file to ingest")
    src.add_argument("--s3-key", metavar="KEY", help="Single S3 object key (requires --s3-bucket)")
    src.add_argument("--s3-prefix", metavar="PREFIX", help="S3 prefix/folder (requires --s3-bucket)")

    parser.add_argument("--s3-bucket", metavar="BUCKET", help="S3 bucket name")
    parser.add_argument("--quarter", metavar="QUARTER", help="Force quarter label, e.g. 2024Q4")
    parser.add_argument("--brand-id", metavar="BRAND_ID", help="Force brand_id")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")

    args = parser.parse_args()

    try:
        if args.file:
            result = ingest_file(
                args.file,
                quarter_override=args.quarter,
                brand_id_override=args.brand_id,
            )
            output = result.model_dump()

        elif args.s3_key:
            if not args.s3_bucket:
                parser.error("--s3-key requires --s3-bucket")
            result = ingest_s3_key(
                args.s3_bucket,
                args.s3_key,
                quarter_override=args.quarter,
                brand_id_override=args.brand_id,
            )
            output = result.model_dump()

        else:  # s3_prefix
            if not args.s3_bucket:
                parser.error("--s3-prefix requires --s3-bucket")
            folder_result = ingest_s3_folder(
                args.s3_bucket,
                args.s3_prefix or "",
                quarter_override=args.quarter,
                brand_id_override=args.brand_id,
            )
            output = folder_result.to_dict()

        if args.json:
            print(json.dumps(output, indent=2))
        else:
            print(f"✅ Ingestion complete")
            print(f"   Succeeded: {output.get('succeeded', 1)}")
            if "errors" in output and output["errors"]:
                print(f"   Failed:    {len(output['errors'])}")
                for err in output["errors"]:
                    print(f"     ✗ {err['key']}: {err['error']}")
            if "doc_id" in output:
                print(f"   doc_id:    {output['doc_id']}")
                print(f"   brand_id:  {output.get('brand_id')}")
                print(f"   quarter:   {output.get('quarter')}")
                print(f"   kpis:      {output.get('kpi_count')}")

    except Exception as exc:
        print(f"❌ Ingestion failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    _cli()
