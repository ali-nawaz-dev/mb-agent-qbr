"""
MBQBRReportFunction — Lambda handler.

Triggered by SQS (mb-business-review-report-jobs queue).
Runs the full 7-step qbr_agent pipeline for a brand/quarter and uploads
the generated PPTX deck and insight logs to S3 under mb-business-review.

Expected SQS message body (JSON):
{
    "job_id":    "uuid",
    "brand_id":  "BRAND123",
    "quarter":   "2024Q4",
    "input_path": "",           // optional: local or S3 path override
    "output_dir": ""            // optional: output directory override
}

Artifacts uploaded to S3:
  decks/{brand_id}/{quarter}/{brand_id}_{quarter}_QBR.pptx
  insights/{brand_id}/{quarter}/{brand_id}_{quarter}_insights.json
  insights/{brand_id}/{quarter}/{brand_id}_{quarter}_insights.csv
  snapshots/{brand_id}/{quarter}.json

Returns partial-batch failure responses for safe SQS retry behaviour.
"""
from __future__ import annotations

import json
import logging
import os
import sys

_task_root = os.environ.get("LAMBDA_TASK_ROOT", "/var/task")
if _task_root not in sys.path:
    sys.path.insert(0, _task_root)

from workers.report_worker import run  # noqa: E402

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event: dict, context) -> dict:
    """Process SQS report job records, returning item-level failure info."""
    batch_item_failures = []

    for record in event.get("Records", []):
        message_id = record["messageId"]
        try:
            body = json.loads(record["body"])
            _process_record(body)
            logger.info(
                "Report generation succeeded",
                extra={"message_id": message_id, "job_id": body.get("job_id")},
            )
        except Exception as exc:
            logger.error(
                "Report generation failed: %s",
                exc,
                exc_info=True,
                extra={"message_id": message_id},
            )
            batch_item_failures.append({"itemIdentifier": message_id})

    return {"batchItemFailures": batch_item_failures}


def _process_record(body: dict) -> None:
    job_id = body.get("job_id", "unknown")
    brand_id = body.get("brand_id", "")
    quarter = body.get("quarter", "")
    input_path = body.get("input_path", "")
    output_dir = body.get("output_dir", "/tmp/qbr_outputs")

    if not brand_id:
        raise ValueError("brand_id is required in the SQS message body")
    if not quarter:
        raise ValueError("quarter is required in the SQS message body")

    logger.info("Running QBR pipeline for brand=%s quarter=%s job=%s", brand_id, quarter, job_id)

    result = run(
        brand_id=brand_id,
        quarter=quarter,
        input_path=input_path,
        output_dir=output_dir,
    )

    if result.get("status") == "error":
        raise RuntimeError(f"Pipeline failed: {result.get('error', 'unknown error')}")

    deck_path = result.get("deck_path", "")
    logger.info("Pipeline complete. deck_path=%s", deck_path)
