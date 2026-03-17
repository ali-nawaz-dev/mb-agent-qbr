"""S3 helpers: list objects by prefix, download file. Uses boto3 and AWS credentials from env or IAM.

Raises on failure — callers must handle exceptions. No silent fallback to local data.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

_ALLOWED_SUFFIXES = (".csv", ".xlsx", ".xls")


def _get_client():
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError("boto3 is required for S3 access. Run: pip install boto3") from exc
    return boto3.client("s3")


def list_folder(bucket: str, prefix: str = "") -> List[Tuple[str, str]]:
    """
    List objects under bucket/prefix matching allowed data file extensions.
    Returns list of (key, etag).
    Raises RuntimeError on any S3 / credential failure — no silent empty return.
    """
    if not bucket:
        raise ValueError("S3 bucket name is required (bucket is empty).")
    try:
        client = _get_client()
        paginator = client.get_paginator("list_objects_v2")
        out: List[Tuple[str, str]] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix or ""):
            for obj in page.get("Contents") or []:
                key = obj.get("Key", "")
                if key.endswith(_ALLOWED_SUFFIXES):
                    out.append((key, obj.get("ETag", "")))
        return out
    except Exception as exc:
        raise RuntimeError(
            f"S3 list_folder failed for s3://{bucket}/{prefix} — "
            f"check bucket name, prefix, and AWS credentials (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_REGION). "
            f"Original error: {exc}"
        ) from exc


def download_file(bucket: str, key: str, local_path: Path) -> None:
    """
    Download bucket/key to local_path.
    Raises RuntimeError on failure — caller must not assume success by checking a bool return.
    """
    try:
        client = _get_client()
        client.download_file(bucket, key, str(local_path))
    except Exception as exc:
        raise RuntimeError(
            f"S3 download_file failed for s3://{bucket}/{key} → {local_path}. "
            f"Check AWS credentials and bucket permissions. Original error: {exc}"
        ) from exc
