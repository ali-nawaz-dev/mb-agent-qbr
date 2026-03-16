"""Shared FastAPI dependencies (auth, etc.)."""
from __future__ import annotations

import os

from fastapi import HTTPException, Request


def optional_api_key(request: Request) -> None:
    """Require QBR_API_KEY when set. Accepts:
    - Authorization: Bearer <key>  (GPT Actions, API clients)
    - X-API-Key: <key>             (alternative header)
    - ?token=<key>                 (query param — for browser download links)
    """
    key = os.environ.get("QBR_API_KEY", "").strip()
    if not key:
        return

    # Check query param first (enables direct browser download links)
    token = request.query_params.get("token", "").strip()

    # Fall back to headers
    if not token:
        auth = request.headers.get("Authorization") or request.headers.get("X-API-Key", "")
        token = auth[7:].strip() if auth.startswith("Bearer ") else auth.strip()

    if not token:
        raise HTTPException(401, "Missing auth. Use Authorization: Bearer header or ?token= query param.")
    if token != key:
        raise HTTPException(403, "Invalid API key")
