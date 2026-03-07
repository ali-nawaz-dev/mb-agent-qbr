"""Resolve master slide template: local assets or S3 (admin-uploaded). Used by pipeline and agent."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOCAL = PROJECT_ROOT / "assets" / "qbr_master_template.potx"


def resolve_master_template_path() -> str:
    """
    Return a local filesystem path to the master template.
    If TEMPLATE_S3_BUCKET and TEMPLATE_S3_KEY are set, download from S3 to a temp file and return that path.
    Otherwise use assets/qbr_master_template.potx.
    """
    bucket = (os.environ.get("TEMPLATE_S3_BUCKET") or "").strip()
    key = (os.environ.get("TEMPLATE_S3_KEY") or "").strip()
    if bucket and key:
        try:
            from store.s3_client import download_file
            suffix = Path(key).suffix or ".potx"
            fd, path = tempfile.mkstemp(suffix=suffix)
            try:
                import os as os_mod
                os_mod.close(fd)
                if download_file(bucket, key, Path(path)):
                    return path
            except Exception:
                try:
                    Path(path).unlink(missing_ok=True)
                except Exception:
                    pass
            # Fall through to local
        except Exception:
            pass
    return str(DEFAULT_LOCAL)


def get_template_info() -> Dict[str, Any]:
    """
    Return info about the master template source for the agent (e.g. "Do you have a master slide?").
    """
    bucket = (os.environ.get("TEMPLATE_S3_BUCKET") or "").strip()
    key = (os.environ.get("TEMPLATE_S3_KEY") or "").strip()
    if bucket and key:
        return {
            "source": "s3",
            "path_or_uri": f"s3://{bucket}/{key}",
            "description": "Master slide template is loaded from S3 (uploaded via admin dashboard). Used for all QBR deck generation.",
        }
    return {
        "source": "local",
        "path_or_uri": str(DEFAULT_LOCAL),
        "description": "Master slide template is the local file assets/qbr_master_template.potx. Used for all QBR deck generation.",
    }
