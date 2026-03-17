"""LangGraph agent: reason over user question and call tools (search, analyze, generate_qbr_report)."""
from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode  # type: ignore

# Lazy imports for optional deps
# Cost: use OpenAI gpt-4o-mini by default (set QBR_AGENT_MODEL=anthropic to use Claude).
def _get_llm():
    import os
    prefer = (os.environ.get("QBR_AGENT_MODEL") or "openai").strip().lower()
    has_openai = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())
    if prefer == "anthropic" and has_anthropic:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model="claude-3-5-sonnet-20241022", temperature=0.2, max_tokens=1024)
    if has_openai:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model="gpt-4o-mini", temperature=0.2, max_tokens=1024)
    if has_anthropic:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model="claude-3-5-sonnet-20241022", temperature=0.2, max_tokens=1024)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model="gpt-4o-mini", temperature=0.2, max_tokens=1024)


def _bind_tools(llm):
    from langchain_core.tools import tool
    from agent.tools import (
        search_documents,
        analyze_metrics,
        generate_chart,
        generate_qbr_report,
        get_template_info,
        list_s3_folder,
        load_s3_folder,
    )

    @tool
    def search_docs(query: str, n_results: int = 5) -> str:
        """Search uploaded documents by meaning. Use for questions like 'revenue Q3', 'customer growth'."""
        results = search_documents(query, n_results=n_results)
        if not results:
            return "No matching documents found."
        # Cap snippet size to reduce tokens (cost)
        return "\n\n".join([f"[{r.get('doc_id', '')}] {r.get('text', '')[:300]}" for r in results])

    @tool
    def get_metrics(brand_id: str = "", quarter: str = "", query: str = "") -> str:
        """Get metrics for a brand/quarter from stored data, or list available brand/quarters. Use before generating a report."""
        import json
        out = analyze_metrics(brand_id=brand_id, quarter=quarter, query=query)
        s = json.dumps(out, indent=2)
        # Cap size to reduce tokens (cost)
        if len(s) > 1200:
            s = s[:1200] + "\n... (truncated)"
        return s

    @tool
    def chart_summary(data: dict) -> str:
        """Summarize metric data for a chart. Pass a dict with 'metrics' or key-value pairs."""
        out = generate_chart(data)
        return str(out)

    @tool
    def run_qbr_report(brand_id: str, quarter: str, input_path: str = "", output_dir: str = "") -> str:
        """Generate a full QBR PowerPoint report for a brand and quarter. Use after data is uploaded or metrics are available."""
        import os
        out = generate_qbr_report(brand_id=brand_id, quarter=quarter, input_path=input_path, output_dir=output_dir)
        if out.get("error"):
            return f"Error: {out['error']}"
        public_url = os.environ.get("QBR_PUBLIC_URL", "").rstrip("/")
        download_url = f"{public_url}/download/deck/{brand_id}/{quarter}" if public_url else f"/download/deck/{brand_id}/{quarter}"
        msg = f"Report generated successfully. Click to download your QBR deck:\n{download_url}"
        if out.get("report_id"):
            msg += f"\nReport ID: {out['report_id']}"
        return msg

    @tool
    def get_master_slide_info() -> str:
        """Say where the master slide template comes from (local file or S3). Use when user asks: do you have a master slide for creating reports?"""
        import json
        return json.dumps(get_template_info(), indent=2)

    @tool
    def list_s3(bucket: str, prefix: str = "") -> str:
        """List CSV/Excel files in an S3 folder (e.g. prefix 'reports/2024Q4')."""
        import json
        s = json.dumps(list_s3_folder(bucket, prefix), indent=2)
        return s[:800] + ("..." if len(s) > 800 else "")

    @tool
    def load_s3(bucket: str, prefix: str = "") -> str:
        """Load CSV/Excel from S3 folder; then use get_metrics or run_qbr_report for loaded brand/quarter."""
        import json
        s = json.dumps(load_s3_folder(bucket, prefix), indent=2)
        return s[:800] + ("..." if len(s) > 800 else "")

    tools = [search_docs, get_metrics, chart_summary, run_qbr_report, get_master_slide_info, list_s3, load_s3]
    return llm.bind_tools(tools), tools


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


def build_agent():
    llm = _get_llm()
    llm_with_tools, tools = _bind_tools(llm)
    tool_node = ToolNode(tools)

    def agent_node(state: AgentState):
        response = llm_with_tools.invoke(state["messages"])
        return {"messages": [response]}

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", _should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "agent")
    return graph.compile()


def _should_continue(state: AgentState) -> Literal["tools", "end"]:
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return "end"
