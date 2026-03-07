"""
Step 3: Metric selection & insight generation (AI — core task).

LLM reasons over normalized data to select 5–7 impactful metrics and produce
'why it matters' per metric. Supports OpenAI, Anthropic, and AWS Bedrock.
Configurable via config/ai_config.yaml (environment: dev | stage | production).
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from .models import Brand, Insight, InsightType


def _trend_view_to_summary(tv: Dict[str, Any]) -> str:
    """Build a short text summary of one trend view for the prompt."""
    name = tv.get("metric_name") or tv.get("metric_id", "?")
    series = tv.get("series") or []
    qoq = tv.get("qoq_change")
    parts = [f"- {name}:"]
    if series:
        last = series[-1] if series else {}
        parts.append(f"  latest value {last.get('value')} ({last.get('period', '')})")
    if qoq is not None:
        parts.append(f"  QoQ change {qoq:.1%}")
    callouts = tv.get("callouts") or []
    if callouts:
        parts.append("  callouts: " + "; ".join(c.get("short_text", "") for c in callouts[:3]))
    return "\n".join(parts)


def _build_prompt(brand: Brand, quarter: str, trend_views: List[Any]) -> str:
    """Build the reasoning prompt: brand context + trend summary."""
    lines = [
        f"Brand: {brand.name} (id: {brand.brand_id})",
        f"Segment: {brand.segment or 'not specified'}",
        f"Quarter: {quarter}",
        "",
        "Trend data (normalized metrics and changes):",
    ]
    for tv in trend_views:
        d = tv if isinstance(tv, dict) else (tv.model_dump() if hasattr(tv, "model_dump") else {})
        lines.append(_trend_view_to_summary(d))
    lines.extend([
        "",
        "Task: Select the 5–7 most impactful metrics for this brand and quarter, and for each write a short executive-ready explanation of why it matters in this brand's context. Filter out low-signal or noisy metrics.",
        "",
        "Respond with a JSON array only, no other text. Each element must have:",
        "  \"metric_id\": string",
        "  \"metric_name\": string",
        "  \"insight_type\": one of trend, anomaly, milestone, definition_change",
        "  \"summary_text\": 1-2 sentences explaining why this metric matters for this brand",
        "",
        "Example format:",
        "[{\"metric_id\": \"revenue\", \"metric_name\": \"Revenue\", \"insight_type\": \"trend\", \"summary_text\": \"Revenue grew 12% QoQ, reflecting strong campaign performance.\"}]",
    ])
    return "\n".join(lines)


def _parse_json_response(text: str) -> List[Dict[str, Any]]:
    """Extract JSON array from model response (handle markdown code blocks)."""
    text = text.strip()
    # Strip markdown code block if present
    if "```" in text:
        match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if match:
            text = match.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Try to find first [...] array
        start = text.find("[")
        if start >= 0:
            depth = 0
            for i in range(start, len(text)):
                if text[i] == "[":
                    depth += 1
                elif text[i] == "]":
                    depth -= 1
                    if depth == 0:
                        data = json.loads(text[start : i + 1])
                        break
            else:
                data = []
        else:
            data = []
    return data if isinstance(data, list) else []


def _call_openai(prompt: str, model_id: str, api_key: str) -> str:
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError("OpenAI provider requires: pip install openai")
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model_id,
        messages=[
            {"role": "system", "content": "You are a QBR analyst. Output only valid JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=int(os.environ.get("QBR_REASONING_MAX_TOKENS", "1500")),
    )
    return (response.choices[0].message.content or "").strip()


def _call_anthropic(prompt: str, model_id: str, api_key: str) -> str:
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("Anthropic provider requires: pip install anthropic")
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=model_id,
        max_tokens=2000,
        system="You are a QBR analyst. Output only valid JSON.",
        messages=[{"role": "user", "content": prompt}],
    )
    text = msg.content[0].text if msg.content else ""
    return text.strip()


def _call_bedrock(prompt: str, model_id: str, region: str) -> str:
    try:
        import boto3
        import json as _json
    except ImportError:
        raise RuntimeError("Bedrock provider requires: pip install boto3")
    client = boto3.client("bedrock-runtime", region_name=region or "us-east-1")
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 2000,
        "system": "You are a QBR analyst. Output only valid JSON.",
        "messages": [{"role": "user", "content": prompt}],
    }
    response = client.invoke_model(
        modelId=model_id,
        body=_json.dumps(body),
        contentType="application/json",
        accept="application/json",
    )
    result = _json.loads(response["body"].read())
    output = (result.get("content") or [{}])[0].get("text", "")
    return output.strip()


def _insight_type(s: str) -> InsightType:
    try:
        return InsightType(s.lower())
    except ValueError:
        return InsightType.TREND


def _find_supporting_values(metric_id: str, trend_views: List[Any]) -> Dict[str, Any]:
    """Get supporting values for this metric from trend_views."""
    for tv in trend_views:
        d = tv if isinstance(tv, dict) else (tv.model_dump() if hasattr(tv, "model_dump") else {})
        if d.get("metric_id") == metric_id:
            return {
                "series": d.get("series", []),
                "qoq_change": d.get("qoq_change"),
                "callouts": [c.get("short_text") for c in (d.get("callouts") or [])],
            }
    return {}


def _dev_fallback_insights(
    brand: Brand,
    quarter: str,
    metric_name_map: Dict[str, str],
    trend_views: List[Any],
) -> List[Insight]:
    """When no API key is set in dev, produce simple insights from trend data so pipeline runs."""
    insights: List[Insight] = []
    for tv in (trend_views or [])[:7]:
        d = tv if isinstance(tv, dict) else (tv.model_dump() if hasattr(tv, "model_dump") else {})
        metric_id = d.get("metric_id", "")
        metric_name = d.get("metric_name") or metric_name_map.get(metric_id, metric_id)
        qoq = d.get("qoq_change")
        series = d.get("series") or []
        last_val = series[-1].get("value") if series else None
        last_period = series[-1].get("period", "") if series else ""
        if qoq is not None and abs(qoq) >= 0.05:
            direction = "increased" if qoq > 0 else "decreased"
            summary = f"{metric_name} {direction} by {qoq:.1%} in {quarter} for {brand.name}."
        else:
            summary = f"{metric_name} for {brand.name} in {quarter}: latest value {last_val} ({last_period})."
        insights.append(
            Insight(
                brand_id=brand.brand_id,
                quarter=quarter,
                metric_id=metric_id,
                metric_name=metric_name,
                insight_type=InsightType.TREND,
                summary_text=summary,
                supporting_values=_find_supporting_values(metric_id, trend_views),
                llm_prompt_id="dev_fallback",
                llm_model_version="none",
            )
        )
    return insights


def select_metrics_and_generate_insights(
    brand: Brand,
    quarter: str,
    metric_name_map: Dict[str, str],
    trends: List[Any],
    trend_views: List[Any],
    ai_config: Dict[str, Any],
) -> List[Insight]:
    """
    Use the configured reasoning model to select 5–7 impactful metrics and produce
    'why it matters' per metric. Supports OpenAI, Anthropic, Bedrock.
    In dev with no API key set, falls back to simple template insights so pipeline runs.
    """
    env = (ai_config.get("environment") or "dev").lower()
    models_cfg = ai_config.get("reasoning_model") or {}
    model_cfg = models_cfg.get(env) or models_cfg.get("dev") or {}
    provider = (model_cfg.get("provider") or "openai").lower()
    model_id = model_cfg.get("model_id") or "gpt-4o-mini"

    prompt = _build_prompt(brand, quarter, trend_views)

    # Dev fallback: no API key -> use template insights
    if env == "dev":
        api_key_openai = os.environ.get("OPENAI_API_KEY", "").strip()
        api_key_anthropic = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if provider == "bedrock":
            # Bedrock uses IAM; no key to check
            pass
        elif not api_key_openai and not api_key_anthropic:
            return _dev_fallback_insights(brand, quarter, metric_name_map, trend_views)

    response_text: str
    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set. Set it or use dev fallback (environment: dev with no key).")
        response_text = _call_openai(prompt, model_id, api_key)
    elif provider == "anthropic":
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set.")
        response_text = _call_anthropic(prompt, model_id, api_key)
    elif provider == "bedrock":
        region = (model_cfg.get("aws_region") or ai_config.get("aws_region") or os.environ.get("AWS_REGION") or "us-east-1")
        response_text = _call_bedrock(prompt, model_id, region)
    else:
        raise ValueError(f"Unknown provider: {provider}. Use openai, anthropic, or bedrock.")

    items = _parse_json_response(response_text)
    insights: List[Insight] = []
    for item in items[:7]:
        if not isinstance(item, dict):
            continue
        metric_id = str(item.get("metric_id", "")).strip() or "unknown"
        metric_name = str(item.get("metric_name", "")).strip() or metric_name_map.get(metric_id, metric_id)
        summary_text = str(item.get("summary_text", "")).strip()
        if not summary_text:
            continue
        insights.append(
            Insight(
                brand_id=brand.brand_id,
                quarter=quarter,
                metric_id=metric_id,
                metric_name=metric_name,
                insight_type=_insight_type(str(item.get("insight_type", "trend"))),
                summary_text=summary_text,
                supporting_values=_find_supporting_values(metric_id, trend_views),
                llm_prompt_id="step3_reasoning",
                llm_model_version=model_id,
            )
        )
    if not insights:
        return _dev_fallback_insights(brand, quarter, metric_name_map, trend_views)
    return insights
