"""
QBR Creator – Overview dashboard.

Run with: streamlit run dashboard/overview.py

- View generated decks and download .pptx files.
- Upload or replace the MB-approved master template.
- Visibility into template governance, ingestion, metrics, historical/trends,
  deck generation, insights log, and execution.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from datetime import datetime

import streamlit as st
import yaml

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

# Project root: parent of dashboard/
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
OUTPUTS_DIR = PROJECT_ROOT / "data" / "outputs"
ASSETS_DIR = PROJECT_ROOT / "assets"
MASTER_FILENAME = "qbr_master_template.potx"
MASTER_PATH = ASSETS_DIR / MASTER_FILENAME


def load_yaml(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def section_master_upload() -> None:
    """Upload or replace the MB-approved PowerPoint master template."""
    st.subheader("Upload master template")
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    current_ok = MASTER_PATH.exists()
    if current_ok:
        size_mb = MASTER_PATH.stat().st_size / (1024 * 1024)
        st.caption(f"Current: {MASTER_PATH.name} ({size_mb:.2f} MB)")
    uploaded = st.file_uploader(
        "Choose a .potx or .pptx file (MB-approved QBR master)",
        type=["potx", "pptx"],
        key="master_upload",
    )
    if uploaded is not None:
        bytes_data = uploaded.read()
        MASTER_PATH.write_bytes(bytes_data)
        st.success(f"Saved as {MASTER_PATH}. New size: {len(bytes_data) / 1024:.1f} KB.")
        st.rerun()
    st.divider()


def section_template_governance() -> None:
    st.subheader("1. Template governance (design + narrative)")
    outline_path = CONFIG_DIR / "qbr_outline.yaml"
    master_ok = MASTER_PATH.exists()
    outline_data = load_yaml(outline_path)
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Master template", "Present" if master_ok else "Missing")
        if master_ok:
            st.caption(str(MASTER_PATH))
        else:
            st.warning("Upload a master above or place it at assets/qbr_master_template.potx")
    with col2:
        if outline_data and "sections" in outline_data:
            n_sections = len(outline_data["sections"])
            n_slides = sum(
                len(s.get("slides", [])) for s in outline_data["sections"]
            )
            st.metric("QBR outline", f"{n_sections} sections, {n_slides} slides")
            layout_keys = set()
            for s in outline_data["sections"]:
                for slide in s.get("slides", []):
                    layout_keys.add(slide.get("layout_key", ""))
            st.caption("Layout keys: " + ", ".join(sorted(layout_keys)))
        else:
            st.metric("QBR outline", "Not loaded")
    st.divider()


def section_ingestion() -> None:
    st.subheader("2. Data ingestion & normalization")
    mapping_path = CONFIG_DIR / "field_mapping.yaml"
    mapping = load_yaml(mapping_path)
    if mapping and "fields" in mapping:
        st.metric("Schema mapping", "Active")
        st.json({k: v.get("source") for k, v in mapping["fields"].items()})
    else:
        st.info("No field_mapping.yaml or no fields defined.")
    # Try to find a recent insights log that implies a successful ingest
    insights_dir = OUTPUTS_DIR / "insights_logs"
    if insights_dir.exists():
        jsons = list(insights_dir.glob("*.json"))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = load_json(latest)
            if data:
                n_insights = len(data.get("insights", []))
                st.metric("Last run (from insights log)", latest.name)
                st.caption(f"Insights: {n_insights}")
        else:
            st.caption("No insights logs found under outputs/insights_logs/")
    else:
        st.caption("No outputs/insights_logs/ directory yet.")
    st.divider()


def section_ai_layer() -> None:
    """AI layer (Step 3) and API key status – how the user sees current config and keys."""
    st.subheader("3a. AI layer (Step 3) & API keys")
    ai_config_path = CONFIG_DIR / "ai_config.yaml"
    ai_config = load_yaml(ai_config_path) if ai_config_path.exists() else {}
    env_name = (ai_config.get("environment") or "dev").lower()
    models_cfg = ai_config.get("reasoning_model") or {}
    model_cfg = models_cfg.get(env_name) or models_cfg.get("dev") or {}
    provider = (model_cfg.get("provider") or "openai").lower()
    model_id = model_cfg.get("model_id") or "gpt-4o-mini"

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Environment", env_name)
    with col2:
        st.metric("Provider", provider)
    with col3:
        st.metric("Model", model_id)

    openai_set = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    anthropic_set = bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())
    st.markdown("**API keys (from environment or .env):**")
    key_col1, key_col2 = st.columns(2)
    with key_col1:
        st.caption(f"OPENAI_API_KEY: {'Set' if openai_set else 'Not set'}")
    with key_col2:
        st.caption(f"ANTHROPIC_API_KEY: {'Set' if anthropic_set else 'Not set'}")

    if env_name == "dev" and not openai_set and not anthropic_set:
        st.info("**Dev fallback active:** No API key set. The CLI will use template-based insights (no LLM call, no cost). Add keys to `.env` or set env vars for real AI.")
    elif (provider == "openai" and openai_set) or (provider == "anthropic" and anthropic_set) or provider == "bedrock":
        st.success("API key or Bedrock credentials available. The pipeline will call the reasoning model for metric selection and insights.")
    else:
        st.warning(f"Provider is **{provider}** but no matching key is set. Set the appropriate key in `.env` or environment, or use dev fallback (environment: dev).")

    # Last run: dev fallback vs real model
    insights_dir = OUTPUTS_DIR / "insights_logs"
    if insights_dir.exists():
        jsons = list(insights_dir.glob("*.json"))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = load_json(latest)
            insights = data.get("insights", [])
            if insights:
                first = insights[0]
                model_ver = first.get("llm_model_version", "")
                prompt_id = first.get("llm_prompt_id", "")
                if model_ver == "none" or prompt_id == "dev_fallback":
                    st.caption(f"**Last run** ({latest.name}): used **dev fallback** (template insights).")
                else:
                    st.caption(f"**Last run** ({latest.name}): used **{model_ver}** (reasoning model).")

    st.caption("Keys are read from the environment. The CLI loads `.env` from the project root automatically. See README → «AI layer and API keys».")
    st.divider()


def section_metric_selection() -> None:
    st.subheader("3. Metric selection & insights")
    baseline_path = CONFIG_DIR / "baseline_kpis.yaml"
    baseline = load_yaml(baseline_path)
    if baseline and "segments" in baseline:
        for seg, metrics in baseline["segments"].items():
            st.write(f"**Segment: {seg}** – {len(metrics)} baseline KPIs")
            st.dataframe(
                [
                    {
                        "metric_id": m.get("metric_id"),
                        "name": m.get("name"),
                        "priority": m.get("priority"),
                    }
                    for m in metrics
                ],
                use_container_width=True,
                hide_index=True,
            )
    else:
        st.info("No baseline_kpis.yaml found.")
    # Sample insights from latest JSON
    insights_dir = OUTPUTS_DIR / "insights_logs"
    if insights_dir.exists():
        jsons = list(insights_dir.glob("*.json"))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = load_json(latest)
            insights = data.get("insights", [])
            if insights:
                st.write("**Sample insights (last run)**")
                for i in insights[:5]:
                    st.markdown(f"- **{i.get('metric_name', '')}** ({i.get('insight_type', '')}): {i.get('summary_text', '')[:120]}...")
    st.divider()


def section_historical_trends() -> None:
    st.subheader("4. Historical snapshots & trend views")
    snapshot_dir = OUTPUTS_DIR / "snapshots"
    if snapshot_dir.exists():
        brands = [d.name for d in snapshot_dir.iterdir() if d.is_dir()]
        st.metric("Snapshot store", f"{len(brands)} brand(s) with snapshots")
        if brands:
            selected = st.selectbox("Brand", brands, key="snapshot_brand")
            if selected:
                quarters_dir = snapshot_dir / selected
                quarters = [f.stem for f in quarters_dir.glob("*.json")]
                st.caption(f"Quarters available: {', '.join(sorted(quarters)) or 'None'}")
    else:
        st.info("No outputs/snapshots/ directory. Use --snapshot-dir to enable.")
    # Trend views from latest insights JSON
    insights_dir = OUTPUTS_DIR / "insights_logs"
    if insights_dir.exists():
        jsons = list(insights_dir.glob("*.json"))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = load_json(latest)
            trend_views = data.get("trend_views", [])
            if trend_views:
                st.write("**Trend views (last run)**")
                for tv in trend_views[:10]:
                    qoq = tv.get("qoq_change")
                    n_callouts = len(tv.get("callouts", []))
                    st.markdown(f"- **{tv.get('metric_name', '')}** – QoQ: {f'{qoq:.1%}' if qoq is not None else 'N/A'}, callouts: {n_callouts}")
    st.divider()


def section_deck_generation() -> None:
    st.subheader("5. Deck generation – view & download")
    pptx_dir = OUTPUTS_DIR / "pptx"
    if not pptx_dir.exists():
        pptx_dir.mkdir(parents=True, exist_ok=True)
    decks = sorted(pptx_dir.glob("*.pptx"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not decks:
        st.caption("No .pptx files in outputs/pptx/. Run the agent to generate decks.")
        st.divider()
        return
    st.metric("Generated decks", len(decks))
    for deck_path in decks:
        name = deck_path.name
        size_kb = deck_path.stat().st_size / 1024
        try:
            mtime = datetime.fromtimestamp(deck_path.stat().st_mtime)
            mtime_str = mtime.strftime("%Y-%m-%d %H:%M")
        except OSError:
            mtime_str = "—"
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            st.text(name)
        with col2:
            st.caption(f"{size_kb:.1f} KB · {mtime_str}")
        with col3:
            file_bytes = deck_path.read_bytes()
            st.download_button(
                label="Download",
                data=file_bytes,
                file_name=name,
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                key=f"dl_{deck_path.resolve().as_posix()}",
            )
    st.divider()


def section_insights_log() -> None:
    st.subheader("6. Insights log (auditability)")
    insights_dir = OUTPUTS_DIR / "insights_logs"
    if insights_dir.exists():
        jsons = list(insights_dir.glob("*.json"))
        csvs = list(insights_dir.glob("*.csv"))
        st.metric("JSON logs", len(jsons))
        st.metric("CSV logs", len(csvs))
        if jsons:
            latest = max(jsons, key=lambda p: p.stat().st_mtime)
            data = load_json(latest)
            has_trend_views = "trend_views" in data
            st.caption(f"Latest: {latest.name}; trend_views included: {has_trend_views}")
    else:
        st.caption("No outputs/insights_logs/ directory yet.")
    schema_path = CONFIG_DIR / "insights_log_schema.json"
    if schema_path.exists():
        st.caption("Schema: config/insights_log_schema.json")
    st.divider()


def section_execution() -> None:
    st.subheader("7. Execution overview")
    st.info("In production, this section would show recent jobs from the metadata DB (e.g. qbr_jobs). For local runs, only file-based outputs are available.")
    st.caption("Recent outputs (from file system):")
    for name in ("pptx", "insights_logs", "snapshots"):
        d = OUTPUTS_DIR / name
        if d.exists():
            if name == "pptx":
                count = len(list(d.glob("*.pptx")))
            elif name == "insights_logs":
                count = len(list(d.glob("*.json"))) + len(list(d.glob("*.csv")))
            elif name == "snapshots":
                count = len(list(d.rglob("*.json")))
            else:
                count = len(list(d.iterdir()))
            st.markdown(f"- **{name}**: {count} item(s)")
    st.divider()


def main() -> None:
    st.set_page_config(page_title="QBR Creator – Overview", layout="wide")
    st.sidebar.markdown("### QBR Creator")
    st.sidebar.markdown("**Diagrams:** `docs/architecture-diagrams.md` — system context, container, sequence, pipeline, AWS topology (Mermaid, GitHub-renderable).")
    st.title("QBR Creator – Overview dashboard")
    st.caption("Upload master template · View & download decks · Template governance · Ingestion · Metrics · Trends · Insights log · Execution.")
    section_master_upload()
    section_deck_generation()
    section_template_governance()
    section_ingestion()
    section_ai_layer()
    section_metric_selection()
    section_historical_trends()
    section_insights_log()
    section_execution()


if __name__ == "__main__":
    main()
