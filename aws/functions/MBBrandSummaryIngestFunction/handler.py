"""
MBBrandSummaryIngestFunction — Lambda handler.

Triggered by SQS (mb-business-review-ingest-jobs queue).
Processes brand summary ingest jobs: downloads files from S3 (or accepts
pre-uploaded S3 keys), runs them through the ingestion pipeline, and
persists structured KPI records + snapshots back to S3.

Expected SQS message body (JSON):
{
    "job_id":    "uuid",
    "brand_id":  "BRAND123",          // optional override
    "quarter":   "2024Q4",            // optional override
    "source": {
        "type":   "s3_key" | "s3_folder",
        "bucket": "mb-business-review",
        "key":    "uploads/BRAND123_2024Q4.csv",  // for s3_key
        "prefix": "uploads/BRAND123/2024Q4/"      // for s3_folder
    }
}

Returns partial-batch failure responses so failed records are retried
individually without reprocessing successful ones.
"""
from __future__ import annotations

import json
import logging
import os
import sys

_task_root = os.environ.get("LAMBDA_TASK_ROOT", "/var/task")
if _task_root not in sys.path:
    sys.path.insert(0, _task_root)

from workers.ingestion_worker import (  # noqa: E402
    FolderIngestionResult,
    ingest_s3_folder,
    ingest_s3_key,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event: dict, context) -> dict:
    """Process SQS ingest job records, returning item-level failure info."""
    batch_item_failures = []

    for record in event.get("Records", []):
        message_id = record["messageId"]
        try:
            body = json.loads(record["body"])
            _process_record(body)
            logger.info(
                "Ingest succeeded",
                extra={"message_id": message_id, "job_id": body.get("job_id")},
            )
        except Exception as exc:
            logger.error(
                "Ingest failed: %s",
                exc,
                exc_info=True,
                extra={"message_id": message_id},
            )
            batch_item_failures.append({"itemIdentifier": message_id})

    return {"batchItemFailures": batch_item_failures}


def _process_record(body: dict) -> None:
    job_id = body.get("job_id", "unknown")
    brand_id = body.get("brand_id")
    quarter = body.get("quarter")
    source = body.get("source", {})
    source_type = source.get("type", "s3_key")
    bucket = source.get("bucket", os.environ.get("S3_BUCKET", "mb-business-review"))

    logger.info("Processing ingest job %s (source_type=%s)", job_id, source_type)

    if source_type == "s3_folder":
        prefix = source.get("prefix", "")
        result: FolderIngestionResult = ingest_s3_folder(
            bucket=bucket,
            prefix=prefix,
            quarter_override=quarter,
            brand_id_override=brand_id,
        )
        logger.info(
            "Folder ingest complete: %d succeeded, %d failed",
            len(result.succeeded),
            len(result.failed),
        )
        if result.failed:
            failed_keys = [e["key"] for e in result.failed]
            raise RuntimeError(f"Partial ingest failure for keys: {failed_keys}")
    else:
        key = source.get("key", "")
        if not key:
            raise ValueError("source.key is required for s3_key source type")
        result_single = ingest_s3_key(
            bucket=bucket,
            key=key,
            quarter_override=quarter,
            brand_id_override=brand_id,
        )
        logger.info(
            "Single-key ingest complete: doc_id=%s kpis=%d",
            result_single.doc_id,
            result_single.kpi_count,
        )
