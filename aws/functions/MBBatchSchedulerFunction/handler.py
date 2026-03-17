"""
MBBatchSchedulerFunction — Lambda handler.

Triggered by EventBridge on a quarterly cron schedule:
  cron(0 6 5 1,4,7,10 ? *)  →  06:00 UTC on 5 Jan / 5 Apr / 5 Jul / 5 Oct

Responsibilities:
  1. Determine the just-ended quarter (e.g. 2024Q4).
  2. Load the list of active brands from the ACTIVE_BRANDS env var
     (comma-separated) or from a future DB query.
  3. Enqueue one report-generation job per brand to the SQS report queue.

Environment variables:
  SQS_REPORT_QUEUE_URL  – URL of mb-business-review-report-jobs queue
  ACTIVE_BRANDS         – comma-separated brand IDs (e.g. BRAND001,BRAND002)
                          Set this in the Lambda console or via Parameter Store.
                          Leave empty to skip (useful during initial rollout).
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone

import boto3

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

_sqs = boto3.client("sqs")


def lambda_handler(event: dict, context) -> dict:
    queue_url = os.environ["SQS_REPORT_QUEUE_URL"]
    active_brands_raw = os.environ.get("ACTIVE_BRANDS", "").strip()

    if not active_brands_raw:
        logger.warning("ACTIVE_BRANDS is empty — no jobs enqueued. Set this env var to enable batch runs.")
        return {"enqueued": 0, "brands": []}

    active_brands = [b.strip() for b in active_brands_raw.split(",") if b.strip()]
    quarter = _current_quarter()

    logger.info("Batch scheduler: quarter=%s brands=%d", quarter, len(active_brands))

    enqueued = []
    for brand_id in active_brands:
        job_id = str(uuid.uuid4())
        message = {
            "job_id": job_id,
            "brand_id": brand_id,
            "quarter": quarter,
            "input_path": "",
            "output_dir": "/tmp/qbr_outputs",
        }
        try:
            _sqs.send_message(
                QueueUrl=queue_url,
                MessageBody=json.dumps(message),
                MessageGroupId=brand_id if "fifo" in queue_url.lower() else None,
            )
            enqueued.append({"brand_id": brand_id, "job_id": job_id, "quarter": quarter})
            logger.info("Enqueued job %s for brand %s / %s", job_id, brand_id, quarter)
        except Exception as exc:
            logger.error("Failed to enqueue job for brand %s: %s", brand_id, exc, exc_info=True)

    logger.info("Batch scheduler complete. Enqueued %d / %d brands.", len(enqueued), len(active_brands))
    return {"enqueued": len(enqueued), "quarter": quarter, "brands": enqueued}


def _current_quarter() -> str:
    """Return the just-ended quarter label, e.g. '2024Q4' when called in January 2025."""
    now = datetime.now(tz=timezone.utc)
    # Scheduler fires in Jan/Apr/Jul/Oct — each represents the prior quarter's end.
    month_to_quarter = {1: "Q4", 4: "Q1", 7: "Q2", 10: "Q3"}
    # The year of the quarter end (Q4 of the prior year when called in Jan)
    year = now.year - 1 if now.month == 1 else now.year
    quarter_label = month_to_quarter.get(now.month, f"Q{(now.month - 1) // 3}")
    return f"{year}{quarter_label}"
