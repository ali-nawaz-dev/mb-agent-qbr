"""
Agent brain: interpret user question, choose tools, return answer (+ optional steps for UI).
Delegates to agent.run (LangGraph).
"""
from __future__ import annotations

from agent.run import run_agent as _run_agent
from agent.run import run_agent_with_steps as _run_agent_with_steps


def run_agent(question: str, recent_upload: dict | None = None) -> str:
    """Run the agent and return the final text answer."""
    return _run_agent(question, recent_upload=recent_upload)


def run_agent_with_steps(question: str, recent_upload: dict | None = None) -> tuple[str, list[dict]]:
    """Run the agent and return (answer, steps) for UI display."""
    return _run_agent_with_steps(question, recent_upload=recent_upload)
