"""Query API: POST /ask, GET /documents, GET /documents/{doc_id}."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.dependencies import optional_api_key
from store.structured import get_extracted, list_documents

router = APIRouter()


class RecentUpload(BaseModel):
    filename: str | None = None
    brand_id: str | None = None
    quarter: str | None = None


class AskRequest(BaseModel):
    question: str
    recent_upload: RecentUpload | None = None


class AskResponse(BaseModel):
    answer: str
    steps: list[dict] | None = None


@router.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, _: None = Depends(optional_api_key)):
    """Ask the AI agent a question. Returns answer and optional steps for UI."""
    from agent.run import run_agent_with_steps
    recent = req.recent_upload.model_dump() if req.recent_upload else None
    answer, steps = run_agent_with_steps(req.question, recent_upload=recent)
    return AskResponse(answer=answer, steps=steps)


@router.get("/documents")
def documents(_: None = Depends(optional_api_key)):
    """List all ingested documents (doc_id, filename, quarter, brand_id)."""
    return {"documents": list_documents()}


@router.get("/documents/{doc_id}")
def get_doc(doc_id: str, _: None = Depends(optional_api_key)):
    """Get full extracted content for a document."""
    doc = get_extracted(doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc
