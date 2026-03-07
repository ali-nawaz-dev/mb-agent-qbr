"""Document search tool (architecture naming). Delegates to agent.tools.search_documents."""
from __future__ import annotations

from agent.tools import search_documents as _search_documents


def search_documents(query: str, n_results: int = 10):
    """Search uploaded documents by semantic similarity."""
    return _search_documents(query, n_results=n_results)
