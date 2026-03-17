"""Vector store for semantic search over documents (ChromaDB).

ChromaDB is a local-dev-only dependency (~300-500 MB installed).
In Lambda environments (detected via LAMBDA_TASK_ROOT), all ChromaDB
calls are silently skipped so the package does not need to be bundled
in the deployment artifact.  All public functions degrade gracefully to
no-ops / empty results when ChromaDB is unavailable.
"""
from __future__ import annotations

import os
from typing import List, Optional

from app.settings import VECTOR_DB_DIR

COLLECTION_NAME = "qbr_documents"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

# True when running inside AWS Lambda (LAMBDA_TASK_ROOT is set by the runtime).
# When True, skip all ChromaDB operations — the package is not in the Lambda
# deployment package, and semantic search is not required for pipeline execution.
_IS_LAMBDA = bool(os.environ.get("LAMBDA_TASK_ROOT"))


def _get_client():
    if _IS_LAMBDA:
        return None
    try:
        import chromadb
        return chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
    except Exception:
        return None


def _chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    if not text or len(text) <= chunk_size:
        return [text] if text else []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return chunks


def _scalar_meta(metadata: Optional[dict]) -> dict:
    """ChromaDB only accepts str, int, float, bool in metadata. Convert/omit others."""
    if not metadata:
        return {}
    out = {}
    for k, v in metadata.items():
        if v is None:
            out[k] = ""
        elif isinstance(v, (str, int, float, bool)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def add_document(doc_id: str, text: str, metadata: Optional[dict] = None) -> None:
    """Index a document's text for semantic search (Chroma uses default embedding). No-op if ChromaDB fails (e.g. env/config)."""
    try:
        client = _get_client()
        if client is None:
            return
        try:
            coll = client.get_collection(COLLECTION_NAME)
        except Exception:
            coll = client.create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
        chunks = _chunk_text(text)
        if not chunks:
            return
        ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
        base_meta = _scalar_meta({**(metadata or {}), "doc_id": doc_id})
        metadatas = [{**base_meta, "chunk_idx": i} for i in range(len(chunks))]
        coll.add(
            documents=chunks,
            ids=ids,
            metadatas=metadatas,
        )
    except Exception:
        pass


def search_documents(query: str, n_results: int = 10) -> List[dict]:
    """Semantic search over indexed documents. Returns list of {doc_id, text, distance}."""
    client = _get_client()
    if client is None:
        return []
    try:
        coll = client.get_collection(COLLECTION_NAME)
    except Exception:
        return []
    results = coll.query(query_texts=[query], n_results=min(n_results, 30))
    out = []
    if results and results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            mid = results["metadatas"][0][i] if results.get("metadatas") else {}
            dist = results["distances"][0][i] if results.get("distances") else None
            out.append({
                "doc_id": mid.get("doc_id", ""),
                "text": doc,
                "distance": dist,
                "metadata": mid,
            })
    return out
