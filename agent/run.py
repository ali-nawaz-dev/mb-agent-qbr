"""Run the agent with a user question and return the final answer plus optional steps for UI."""
from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from .graph import build_agent

# Human-readable labels for tool names (for UI "thinking" display)
TOOL_LABELS = {
    "search_docs": "Searching documents",
    "get_metrics": "Getting metrics",
    "chart_summary": "Summarizing chart data",
    "run_qbr_report": "Generating QBR report",
    "list_s3": "Listing S3 files",
    "load_s3": "Loading from S3",
}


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


def _messages_to_steps(messages: list) -> list[dict]:
    """Convert graph messages into a list of steps for UI (thinking → tool → tool result → … → done)."""
    steps = []
    n = len(messages)
    for i, msg in enumerate(messages):
        is_last = i == n - 1
        if isinstance(msg, AIMessage):
            if getattr(msg, "tool_calls", None):
                if (getattr(msg, "content", None) or "").strip() and not is_last:
                    steps.append({"type": "thinking", "content": (msg.content or "").strip()[:500]})
                for tc in msg.tool_calls or []:
                    name = (getattr(tc, "name", None) or (tc.get("name") if isinstance(tc, dict) else None) or "").replace(" ", "_")
                    args = (tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", None)) or {}
                    steps.append({
                        "type": "tool_start",
                        "tool": name,
                        "label": TOOL_LABELS.get(name, name),
                        "args": args,
                    })
            elif (getattr(msg, "content", None) or "").strip() and not is_last:
                steps.append({"type": "thinking", "content": (msg.content or "").strip()[:500]})
        elif isinstance(msg, ToolMessage):
            name = getattr(msg, "name", "") or "tool"
            content = (getattr(msg, "content", None) or "")[:400]
            steps.append({
                "type": "tool_end",
                "tool": name,
                "label": TOOL_LABELS.get(name, name),
                "result_preview": content + ("..." if len(getattr(msg, "content", "") or "") > 400 else ""),
            })
    return steps


def run_agent(question: str, recent_upload: dict | None = None) -> str:
    """Invoke the agent with a single question; return the final text response."""
    answer, _ = run_agent_with_steps(question, recent_upload)
    return answer


def run_agent_with_steps(question: str, recent_upload: dict | None = None) -> tuple[str, list[dict]]:
    """Invoke the agent and return (final_answer, steps) for UI display."""
    graph = build_agent()
    system_content = _build_system_context(recent_upload)
    messages = [SystemMessage(content=system_content), HumanMessage(content=question)]
    result = graph.invoke({"messages": messages})
    messages_out = result.get("messages", [])
    steps = _messages_to_steps(messages_out)
    if not messages_out:
        return "No response from agent.", steps
    last = messages_out[-1]
    if hasattr(last, "content") and (not getattr(last, "tool_calls", None) or not last.tool_calls):
        answer = (last.content or "").strip() or "Done."
        return answer, steps
    return "Done.", steps
