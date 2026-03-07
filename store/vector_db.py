"""
Vector DB layer (architecture naming). Re-exports ChromaDB-backed semantic search.
Use for document search in the agent; replace with pgvector/Qdrant/Pinecone in production if needed.
"""
from __future__ import annotations

from store.vector_store import add_document, search_documents

__all__ = ["add_document", "search_documents"]
