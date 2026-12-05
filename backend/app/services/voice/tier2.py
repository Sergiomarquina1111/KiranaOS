"""Tier 2 LLM structured cart parser over top-k candidate SKUs & customers only."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.llm import LLMGateway, LLMResult, build_default_gateway
from app.services.voice.normalize import FILLER_WORDS, transliterate_devanagari
from app.services.voice.tier1 import (
    Tier1ParseResult,
    match_customer_candidates,
    parse_tier1,
    score_phrase_against_products,
)

MAX_CANDIDATE_SKUS = 12
MAX_CANDIDATE_CUSTOMERS = 5

SYSTEM_PROMPT = (
    "You are a precision Indian kirana store order parser. "
    "Extract ordered items, integer quantities, payment mode (cash, upi, or udhaar), "
    "and customer_id (ONLY when payment is udhaar) from code-mixed Hinglish, Hindi, or English speech.\n"
    "Strict rules:\n"
    "1. ONLY pick sku values from the provided Candidate SKUs list and customer_id values from Candidate Customers.\n"
    "2. Payment mode rules: if the utterance mentions udhaar, udhar, khata, khate, likh do, likh dena, likho, likhna, baad me, or baaki, set payment='udhaar' and pick the matching customer_id. If it mentions upi, gpay, phonepe, paytm, qr, or online, set payment='upi' and customer_id=null. Otherwise set payment='cash' and customer_id=null.\n"
    "3. Ignore context descriptors (kapde dhone, bathroom, pooja, chai ke saath, sabzi, nashte) — only include items being ordered.\n"
    "4. If an item is NOT in Candidate SKUs (electronics, medicines, unlisted brands), put its phrase in unknown_items and do NOT substitute another SKU.\n"
    "5. Honor corrections (nahi nahi, sorry, galti se) and negations (mat dena, nahi chahiye, cancel).\n"
    "6. Align spoken pack weights (e.g. '5 kilo atta' for a 5kg pack is qty 1; 'ek darjan' is qty 12)."
)


class Tier2CartItem(BaseModel):
    sku: str = Field(min_length=1)
    qty: int = Field(default=1, ge=1)


class Tier2CartSchema(BaseModel):
    items: list[Tier2CartItem] = Field(default_factory=list)
    payment: Literal["cash", "upi", "udhaar"] = "cash"
    customer_id: str | None = None
    unknown_items: list[str] = Field(default_factory=list)


def retrieve_top_k_candidates(
    utterance: str,
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    tier1_res: Tier1ParseResult | None = None,
    max_skus: int = MAX_CANDIDATE_SKUS,
    max_customers: int = MAX_CANDIDATE_CUSTOMERS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Retrieve ONLY top-k candidate SKUs & customers (never dump full catalog into prompt)."""
    sku_scores: dict[str, float] = {}
    sku_map = {(p.get("sku") or p.get("id")): p for p in products}

    if tier1_res:
        for c in tier1_res.candidate_skus:
            sku_scores[c["sku"]] = max(sku_scores.get(c["sku"], 0.0), float(c.get("score", 0.0)))

    roman = transliterate_devanagari(utterance).lower()
    roman_clean = re.sub(r"[^a-z0-9\s]", " ", roman)
    tokens = [t for t in roman_clean.split() if len(t) >= 3 and t not in FILLER_WORDS]

    # Score individual content words + bigrams so compound/unsplit phrases get candidate coverage
    probes = [roman_clean] + tokens + [
        f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)
    ]
    for probe in probes[:16]:
        for m in score_phrase_against_products(probe, products, top_k=3):
            sku_scores[m.sku] = max(sku_scores.get(m.sku, 0.0), m.score)

    ranked_skus = sorted(sku_scores.items(), key=lambda kv: kv[1], reverse=True)[:max_skus]
    candidate_skus = [
        {
            "sku": sku,
            "name": sku_map[sku]["name"],
            "aliases": sku_map[sku].get("aliases", [])[:4],
            "price": float(sku_map[sku].get("price", 0)),
        }
        for sku, _ in ranked_skus
        if sku in sku_map
    ]

    if tier1_res and tier1_res.candidate_customers:
        candidate_customers = tier1_res.candidate_customers[:max_customers]
    else:
        candidate_customers, _ = match_customer_candidates(utterance, customers, top_k=max_customers)

    return candidate_skus, candidate_customers


def _build_prompt(
    utterance: str,
    candidate_skus: list[dict[str, Any]],
    candidate_customers: list[dict[str, Any]],
) -> str:
    sku_lines = "\n".join(
        f"- sku={c['sku']} | name={c['name']} | aliases={','.join(c['aliases'])} | price={c['price']}"
        for c in candidate_skus
    ) or "(none)"
    cust_lines = "\n".join(
        f"- id={c['id']} | name={c['name']} | aliases={','.join(c.get('aliases', [])[:3])}"
        for c in candidate_customers
    ) or "(none)"

    return (
        f"Utterance: {utterance}\n\n"
        f"Candidate SKUs (ONLY allowed sku IDs):\n{sku_lines}\n\n"
        f"Candidate Customers (ONLY allowed customer_id values):\n{cust_lines}\n\n"
        "Return strict JSON matching the schema."
    )


def _deterministic_tier2_disambiguate(
    utterance: str,
    tier1_res: Tier1ParseResult,
    candidate_skus: list[dict[str, Any]],
    candidate_customers: list[dict[str, Any]],
) -> Tier2CartSchema:
    """Deterministic fallback when LLM_MODE=off or provider fails."""
    items = [Tier2CartItem(sku=it["sku"], qty=it["qty"]) for it in tier1_res.items]
    existing_skus = {it.sku for it in items}
    cand_sku_ids = {c["sku"] for c in candidate_skus}

    # Resolve any unknown phrase that actually maps strongly to a candidate alias token
    resolved_unknowns: list[str] = []
    for unk in tier1_res.unknown_items:
        # Check if multiple candidate SKUs are packed into one unknown phrase (e.g. "haldi mirchi")
        words = unk.split()
        matched_any = False
        if len(words) >= 2:
            for w in words:
                if len(w) < 3 or w in FILLER_WORDS:
                    continue
                sub = [c for c in candidate_skus if c["sku"] in cand_sku_ids]
                hits = score_phrase_against_products(
                    w,
                    [{"sku": c["sku"], "name": c["name"], "aliases": c["aliases"], "price": c["price"]} for c in sub],
                    top_k=1,
                )
                if hits and hits[0].score >= 0.72 and hits[0].sku not in existing_skus:
                    items.append(Tier2CartItem(sku=hits[0].sku, qty=1))
                    existing_skus.add(hits[0].sku)
                    matched_any = True
        if not matched_any:
            resolved_unknowns.append(unk)

    customer_id = tier1_res.customer_id if tier1_res.payment == "udhaar" else None
    if tier1_res.payment == "udhaar" and customer_id is None and candidate_customers:
        if candidate_customers[0]["score"] >= 0.60:
            customer_id = candidate_customers[0]["id"]

    return Tier2CartSchema(
        items=items,
        payment=tier1_res.payment if tier1_res.payment in ("cash", "upi", "udhaar") else "cash",
        customer_id=customer_id,
        unknown_items=resolved_unknowns,
    )


def parse_tier2(
    utterance: str,
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    tier1_res: Tier1ParseResult | None = None,
    gateway: LLMGateway | None = None,
    use_tier3: bool = False,
) -> tuple[dict[str, Any], LLMResult[Tier2CartSchema]]:
    """Run structured Tier 2 parse over candidate shortlist and strictly reject unknown SKUs."""
    t1 = tier1_res or parse_tier1(utterance, products, customers)
    cand_skus, cand_customers = retrieve_top_k_candidates(utterance, products, customers, t1)
    allowed_skus = {c["sku"]: c for c in cand_skus}
    allowed_custs = {c["id"]: c for c in cand_customers}

    gw = gateway or build_default_gateway()
    prompt = _build_prompt(utterance, cand_skus, cand_customers)

    def _fallback() -> Tier2CartSchema:
        return _deterministic_tier2_disambiguate(utterance, t1, cand_skus, cand_customers)

    llm_res = gw.generate_structured(
        schema=Tier2CartSchema,
        prompt=prompt,
        fallback_fn=_fallback,
        system_prompt=SYSTEM_PROMPT,
        use_tier3=use_tier3,
    )

    # Strict validation: reject any hallucinated SKU or customer_id outside candidate shortlist
    raw_out = llm_res.data
    valid_items: list[dict[str, Any]] = []
    rejected_skus: list[str] = []
    seen_skus: dict[str, dict[str, Any]] = {}

    for item in raw_out.items:
        if item.sku not in allowed_skus:
            rejected_skus.append(item.sku)
            continue
        meta = allowed_skus[item.sku]
        if item.sku in seen_skus:
            seen_skus[item.sku]["qty"] += item.qty
            seen_skus[item.sku]["line_total"] = round(meta["price"] * seen_skus[item.sku]["qty"], 2)
        else:
            entry = {
                "sku": item.sku,
                "name": meta["name"],
                "qty": item.qty,
                "price": meta["price"],
                "line_total": round(meta["price"] * item.qty, 2),
                "confidence": 0.92 if llm_res.meta.provider != "fallback" else 0.78,
                "match_reason": f"tier2_{llm_res.meta.provider}",
            }
            seen_skus[item.sku] = entry
            valid_items.append(entry)

    payment = raw_out.payment
    customer_id = raw_out.customer_id if (payment == "udhaar" and raw_out.customer_id in allowed_custs) else None
    customer_name = allowed_custs[customer_id]["name"] if customer_id else None

    unknowns = list(raw_out.unknown_items) + [s for s in rejected_skus if s not in raw_out.unknown_items]

    normalized_out = {
        "items": valid_items,
        "payment": payment,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "unknown_items": unknowns,
        "rejected_skus": rejected_skus,
        "confidence": 0.90 if llm_res.meta.provider != "fallback" else t1.confidence,
        "field_confidences": {
            "items": 0.92 if valid_items and llm_res.meta.provider != "fallback" else t1.field_confidences["items"],
            "payment": 0.95 if llm_res.meta.provider != "fallback" else t1.field_confidences["payment"],
            "customer": 0.92 if (payment != "udhaar" or customer_id) else 0.50,
        },
        "normalized_utterance": t1.normalized_utterance,
    }
    return normalized_out, llm_res
