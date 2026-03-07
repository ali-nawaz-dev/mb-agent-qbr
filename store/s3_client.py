"""S3 helpers: list objects by prefix, download file. Uses boto3 and AWS credentials from env or IAM."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

_ALLOWED_SUFFIXES = (".csv", ".xlsx", ".xls")


def _get_client():
    import boto3
    return boto3.client("s3")


def list_folder(bucket: str, prefix: str = "") -> List[Tuple[str, str]]:
    """
    List objects under bucket/prefix. Returns list of (key, etag) for keys ending in .csv, .xlsx, .xls.
    prefix can be a folder path (e.g. 'reports/2024Q4/'); no leading slash.
    """
    try:
        client = _get_client()
        paginator = client.get_paginator("list_objects_v2")
        out = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix or ""):
            for obj in page.get("Contents") or []:
                key = obj.get("Key", "")
                if key.endswith(_ALLOWED_SUFFIXES):
                    out.append((key, obj.get("ETag", "")))
        return out
    except Exception as e:
        return []  # Caller can check empty and infer failure; or we could raise


def download_file(bucket: str, key: str, local_path: Path) -> bool:
    """Download bucket/key to local_path. Returns True on success."""
    try:
        client = _get_client()
        client.download_file(bucket, key, str(local_path))
        return True
    except Exception:
        return False
