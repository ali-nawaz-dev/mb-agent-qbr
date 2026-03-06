from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from .models import GenerationConfig
from .pipeline import run_pipeline


def generate_qbr_for_brand(config: GenerationConfig) -> None:
    """Run the seven-step QBR workflow. See docs/workflow-seven-steps.md."""
    run_pipeline(config)


def _parse_args() -> GenerationConfig:
    parser = argparse.ArgumentParser(description="Generate a QBR deck for a brand.")
    parser.add_argument("--brand-id", required=True, help="Brand identifier")
    parser.add_argument("--quarter", required=True, help="Quarter label, e.g. 2024Q4")
    parser.add_argument(
        "--input",
        required=True,
        help="Path to the quarterly data file (CSV) for this brand",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Base output directory for decks and logs",
    )
    parser.add_argument(
        "--master-template-path",
        default="assets/qbr_master_template.potx",
        help="Path to the MB-approved PowerPoint master template",
    )
    parser.add_argument(
        "--snapshot-dir",
        default=None,
        help="Directory for KPI snapshots (enables load/save of prior-quarter data for QoQ trends)",
    )
    parser.add_argument(
        "--history-horizon",
        type=int,
        default=4,
        help="Number of prior quarters to load from snapshot store (default: 4)",
    )
    args = parser.parse_args()
    return GenerationConfig(
        brand_id=args.brand_id,
        quarter=args.quarter,
        input_path=args.input,
        output_dir=args.output_dir,
        master_template_path=args.master_template_path,
        snapshot_dir=args.snapshot_dir,
        history_horizon_quarters=args.history_horizon,
    )


def main() -> None:
    # Load .env from project root so OPENAI_API_KEY / ANTHROPIC_API_KEY are set if present
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    config = _parse_args()
    generate_qbr_for_brand(config)


if __name__ == "__main__":
    main()

