"""Run the agent with a user question and return the final answer."""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from .graph import build_agent


def _build_system_context(recent_upload: dict | None) -> str:
    parts = [
        "QBR assistant: search docs, get_metrics, run_qbr_report, list_s3/load_s3. Reply briefly.",
        "Filename like BRANDID_YYYYQN (e.g. BRAND123_2024Q4.csv) → call run_qbr_report(brand_id, quarter). Do not search for the filename.",
        "S3: list_s3(bucket, prefix) then load_s3(bucket, prefix); then get_metrics or run_qbr_report for loaded brand/quarter.",
    ]
    if recent_upload and (recent_upload.get("brand_id") or recent_upload.get("quarter")):
        bid = recent_upload.get("brand_id") or ""
        q = recent_upload.get("quarter") or ""
        parts.append(f"Recent upload: brand_id={bid!r}, quarter={q!r}. For 'this file' or 'report from it' use run_qbr_report with those.")
    return "\n".join(parts)


def run_agent(question: str, recent_upload: dict | None = None) -> str:
    """Invoke the agent with a single question; return the final text response."""
    graph = build_agent()
    system_content = _build_system_context(recent_upload)
    messages = [SystemMessage(content=system_content), HumanMessage(content=question)]
    result = graph.invoke({"messages": messages})
    messages_out = result.get("messages", [])
    if not messages_out:
        return "No response from agent."
    last = messages_out[-1]
    if hasattr(last, "content"):
        return last.content or "Done."
    return str(last)
