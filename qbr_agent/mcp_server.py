from __future__ import annotations

"""
MCP server wrapper for QBR Creator.

This exposes the QBR pipeline as an MCP tool so it can be used from
GPT Store apps and other MCP-compatible clients.

Tool:
- run_qbr: run the seven-step QBR workflow for a single brand/quarter.
"""

from pathlib import Path
from typing import Optional, Dict, Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from .models import GenerationConfig
from .pipeline import run_pipeline


# Load .env from project root so OPENAI_API_KEY / ANTHROPIC_API_KEY are available
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# FastMCP server instance
mcp = FastMCP("qbr-creator")


@mcp.tool()
def run_qbr(
    brand_id: str,
    quarter: str,
    input_path: str,
    output_dir: str = "outputs",
    snapshot_dir: Optional[str] = "outputs/snapshots",
    master_template_path: str = "assets/qbr_master_template.potx",
    history_horizon_quarters: int = 4,
) -> Dict[str, Any]:
    """
    Run the seven-step QBR workflow for a single brand and quarter.

    This wraps the existing Python entrypoint so MCP clients can invoke
    QBR generation as a tool. It returns basic metadata about outputs.
    """
    config = GenerationConfig(
        brand_id=brand_id,
        quarter=quarter,
        input_path=input_path,
        output_dir=output_dir,
        master_template_path=master_template_path,
        snapshot_dir=snapshot_dir,
        history_horizon_quarters=history_horizon_quarters,
    )
    run_pipeline(config)

    # Discover latest deck and insights for this run
    base = Path(output_dir)
    deck_dir = base / "pptx"
    insights_dir = base / "insights_logs"
    snapshot_base = Path(snapshot_dir) if snapshot_dir else None

    deck_path: Optional[str] = None
    if deck_dir.exists():
        pattern = f"{brand_id}_{quarter}_QBR*.pptx"
        decks = sorted(
            deck_dir.glob(pattern),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if decks:
            deck_path = str(decks[0])

    latest_insights: Optional[Dict[str, Any]] = None
    if insights_dir.exists():
        import json as _json

        jsons = list(insights_dir.glob("*.json"))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = _json.loads(latest.read_text(encoding="utf-8"))
            latest_insights = {
                "path": str(latest),
                "insight_count": len(data.get("insights", [])),
                "preview": data.get("insights", [])[:5],
            }

    return {
        "brand_id": brand_id,
        "quarter": quarter,
        "output_dir": str(base),
        "deck_path": deck_path,
        "insights": latest_insights,
        "snapshot_dir": str(snapshot_base) if snapshot_base else None,
    }


def main() -> None:
    """Entry point for running this module as an MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()

