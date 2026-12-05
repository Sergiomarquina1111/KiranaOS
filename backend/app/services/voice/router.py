"""Confidence-gated voice-to-cart cascade router (Tier 1 -> Tier 2 Ollama/fallback -> optional Tier 3)."""

from __future__ import annotations

import time
from typing import Any, Literal

from app import config
from app.core.llm import LLMGateway, build_default_gateway
from app.services.voice.tier1 import parse_tier1
from app.services.voice.tier2 import parse_tier2


def route_voice_parse(
    utterance: str,
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    mode: Literal["cascade", "tier1_only", "llm_only"] = "cascade",
    threshold: float | None = None,
    gateway: LLMGateway | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    thresh = config.VOICE_CONFIDENCE_THRESHOLD if threshold is None else threshold
    gw = gateway or build_default_gateway()

    t1 = parse_tier1(utterance, products, customers)

    if mode == "tier1_only" or (mode == "cascade" and t1.confidence >= thresh):
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "items": t1.items,
            "payment": t1.payment,
            "customer_id": t1.customer_id,
            "customer_name": t1.customer_name,
            "unknown_items": t1.unknown_items,
            "confidence": t1.confidence,
            "field_confidences": t1.field_confidences,
            "tier_used": "tier1",
            "escalated": False,
            "llm_called": False,
            "schema_failed": False,
            "used_fallback": False,
            "model_used": "tier1-symbolic",
            "latency_ms": latency_ms,
            "tokens_in": 0,
            "tokens_out": 0,
            "est_cost_usd": 0.0,
            "normalized_utterance": t1.normalized_utterance,
            "threshold_used": thresh,
        }

    t2_out, llm_res = parse_tier2(
        utterance=utterance,
        products=products,
        customers=customers,
        tier1_res=t1,
        gateway=gw,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    meta = llm_res.meta
    if meta.provider == "fallback":
        tier_label = "deterministic_tier2_off" if gw.mode == "off" else "tier2_fallback"
    elif meta.from_cache:
        tier_label = f"tier2_replay_{meta.provider}"
    else:
        tier_label = f"tier2_{meta.provider}"

    llm_called = meta.provider != "fallback"

    return {
        "items": t2_out["items"],
        "payment": t2_out["payment"],
        "customer_id": t2_out["customer_id"],
        "customer_name": t2_out["customer_name"],
        "unknown_items": t2_out["unknown_items"],
        "confidence": t2_out["confidence"],
        "field_confidences": t2_out["field_confidences"],
        "tier_used": tier_label,
        "escalated": True,
        "llm_called": llm_called,
        "schema_failed": meta.schema_failed,
        "used_fallback": meta.used_fallback,
        "fallback_reason": meta.fallback_reason,
        "model_used": meta.model,
        "latency_ms": meta.latency_ms if meta.from_cache else latency_ms,
        "tokens_in": meta.tokens_in,
        "tokens_out": meta.tokens_out,
        "est_cost_usd": meta.est_cost_usd,
        "normalized_utterance": t2_out["normalized_utterance"],
        "threshold_used": thresh,
    }
