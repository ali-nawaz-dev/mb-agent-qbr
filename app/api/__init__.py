"""API route modules (upload, query, report)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api import report_routes, query_routes, upload_routes

api_router = APIRouter()
api_router.include_router(upload_routes.router, tags=["upload"])
api_router.include_router(query_routes.router, tags=["query"])
api_router.include_router(report_routes.router, tags=["report"])

__all__ = ["api_router"]
