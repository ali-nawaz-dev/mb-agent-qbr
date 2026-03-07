"""Shared FastAPI dependencies (auth, etc.)."""
from __future__ import annotations

import os

from fastapi import HTTPException, Request


def optional_api_key(request: Request) -> None:
    """Require QBR_API_KEY in header when env QBR_API_KEY is set. No-op otherwise."""
    key = os.environ.get("QBR_API_KEY", "").strip()
    if not key:
        return
    auth = request.headers.get("Authorization") or request.headers.get("X-API-Key")
    if not auth:
        raise HTTPException(401, "Missing Authorization or X-API-Key")
    token = auth[7:].strip() if auth.startswith("Bearer ") else auth.strip()
    if token != key:
        raise HTTPException(403, "Invalid API key")
