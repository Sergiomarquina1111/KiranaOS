"""Tier 1 deterministic Hinglish voice-to-cart parser using rapidfuzz + Hinglish phonetic keys."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

from app.services.voice.normalize import (
    DOZEN_WORDS,
    FILLER_WORDS,
    NEGATION_TRIGGERS,
    NUMBER_WORDS,
    PAYMENT_KEYWORDS,
    UNIT_WORDS,
    transliterate_devanagari,
)

# Stopwords stripped before fuzzy SKU matching
_SKU_STOPWORDS = FILLER_WORDS | UNIT_WORDS | {
    "ji", "chhota", "bada", "naya", "purana", "sasta", "meetha", "meethi",
    "fresh", "packet", "thaili", "ka", "ki", "ke", "wala", "wali",
    "dhone", "khane", "saath", "peene", "pakane", "bathroom", "kapde",
    "subah", "pooja", "nashte", "bachhon", "sabzi",
}


def hinglish_phonetic_key(text: str) -> str:
    """Normalize Hinglish/English phonetic variants into a canonical consonant-vowel key."""
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    replacements = [
        ("ph", "f"),
        ("bh", "b"),
        ("dh", "d"),
        ("th", "t"),
        ("kh", "k"),
        ("gh", "g"),
        ("chh", "c"),
        ("ch", "c"),
        ("sh", "s"),
        ("zh", "j"),
        ("z", "j"),
        ("w", "v"),
        ("q", "k"),
        ("ee", "i"),
        ("ie", "i"),
        ("ea", "i"),
        ("oo", "u"),
        ("ou", "u"),
        ("aa", "a"),
        ("ck", "k"),
    ]
    for src, dst in replacements:
        s = s.replace(src, dst)
    s = re.sub(r"c(?=[aou])", "k", s)
    s = re.sub(r"(.)\1+", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


@dataclass
class CandidateMatch:
    sku: str
    name: str
    price: float
    score: float
    reason: str


@dataclass
class Tier1ParseResult:
    items: list[dict[str, Any]]
    payment: str
    customer_id: str | None
    customer_name: str | None
    unknown_items: list[str]
    confidence: float
    field_confidences: dict[str, float]
    candidate_skus: list[dict[str, Any]]
    candidate_customers: list[dict[str, Any]]
    normalized_utterance: str
    signals: dict[str, Any] = field(default_factory=dict)


def _strip_honorifics(text: str) -> str:
    tokens = [
        t for t in text.lower().split()
        if t not in {"ji", "bhai", "sahab", "wale", "ke", "ko", "ki", "ka", "pe", "ne", "mrs", "mr"}
    ]
    return " ".join(tokens).strip()


def match_customer_candidates(
    text: str,
    customers: list[dict[str, Any]],
    top_k: int = 5,
) -> tuple[list[dict[str, Any]], str | None]:
    """Match customer references in text and return ranked candidates + matched span."""
    roman = transliterate_devanagari(text).lower()
    roman_clean = re.sub(r"[^a-z0-9\s]", " ", roman)
    roman_clean = re.sub(r"\s+", " ", roman_clean).strip()
    words = roman_clean.split()

    scored: list[tuple[float, dict[str, Any], str]] = []
    for cust in customers:
        names = [cust.get("name", "")] + list(cust.get("aliases", []))
        best_score = 0.0
        best_span = ""
        for alias in names:
            alias_norm = _strip_honorifics(re.sub(r"[^a-z0-9\s]", " ", alias.lower()))
            if not alias_norm:
                continue
            alias_words = alias_norm.split()
            alias_pk = hinglish_phonetic_key(alias_norm)
            for win_len in (len(alias_words), max(1, len(alias_words) - 1), len(alias_words) + 1):
                if win_len <= 0 or win_len > len(words):
                    continue
                for i in range(len(words) - win_len + 1):
                    window_raw = " ".join(words[i : i + win_len])
                    window = _strip_honorifics(window_raw)
                    if not window:
                        continue
                    if window == alias_norm:
                        s = 0.99
                    elif alias_norm in window or (len(window) >= 4 and window in alias_norm and len(alias_words) == 1):
                        s = 0.92
                    else:
                        r1 = fuzz.ratio(window, alias_norm) / 100.0
                        r2 = fuzz.ratio(hinglish_phonetic_key(window), alias_pk) / 100.0
                        s = 0.6 * r1 + 0.4 * r2
                    if s > best_score:
                        best_score = s
                        # Include trailing honorific if present in raw window
                        span_end = i + win_len
                        if span_end < len(words) and words[span_end] in {"ji", "bhai", "aunty", "uncle", "didi"}:
                            best_span = " ".join(words[i : span_end + 1])
                        else:
                            best_span = window_raw
        if best_score >= 0.55:
            scored.append((round(best_score, 4), cust, best_span))

    scored.sort(key=lambda x: x[0], reverse=True)
    candidates = [
        {
            "id": c["id"],
            "name": c["name"],
            "aliases": c.get("aliases", []),
            "score": sc,
            "matched_span": span,
        }
        for sc, c, span in scored[:top_k]
    ]
    top_span = scored[0][2] if scored and scored[0][0] >= 0.80 else None
    return candidates, top_span


def score_phrase_against_products(
    phrase: str,
    products: list[dict[str, Any]],
    weight_hint: str | None = None,
    top_k: int = 5,
) -> list[CandidateMatch]:
    phrase_norm = re.sub(r"[^a-z0-9\s]", " ", phrase.lower())
    phrase_tokens = [t for t in phrase_norm.split() if t and t not in _SKU_STOPWORDS]
    if not phrase_tokens:
        phrase_tokens = phrase_norm.split()
    query_clean = " ".join(phrase_tokens).strip()
    if not query_clean:
        return []
    query_pk = hinglish_phonetic_key(query_clean)
    query_tok_set = set(phrase_tokens)

    matches: list[CandidateMatch] = []
    for p in products:
        sku = p.get("sku") or p.get("id")
        name = p.get("name", "")
        aliases = list(p.get("aliases", []))
        name_clean = re.sub(r"[^a-z0-9\s]", " ", name.lower())
        name_no_size = re.sub(r"\b\d+(?:g|kg|ml|l|ltr|pc)\b", " ", name_clean).strip()
        name_no_size = re.sub(r"\s+", " ", name_no_size)

        combined_profile = " ".join([name_no_size] + [
            re.sub(r"[^a-z0-9\s]", " ", a.lower()).strip() for a in aliases
        ])
        combined_profile = re.sub(r"\s+", " ", combined_profile).strip()
        search_strings = [name_no_size, name_clean, combined_profile] + [
            re.sub(r"[^a-z0-9\s]", " ", a.lower()).strip() for a in aliases
        ]
        search_strings = [s for s in search_strings if s]

        best = 0.0
        reason = "fuzzy"
        for target in search_strings:
            target_pk = hinglish_phonetic_key(target)
            target_tokens = set(target.split())
            if query_clean == target or query_pk == target_pk:
                score = 0.99
                reason = "exact_alias"
            else:
                ratio = fuzz.ratio(query_clean, target) / 100.0
                pk_ratio = fuzz.ratio(query_pk, target_pk) / 100.0
                tset = fuzz.token_set_ratio(query_clean, target) / 100.0
                # Penalize extra unknown modifier words in query (e.g., "almond milk" vs "milk")
                unmatched_q = query_tok_set - target_tokens
                # Check phonetic overlap for unmatched words
                target_pks = {hinglish_phonetic_key(t) for t in target_tokens}
                truly_unmatched = [
                    qt for qt in unmatched_q
                    if hinglish_phonetic_key(qt) not in target_pks
                    and max((fuzz.ratio(qt, tt) / 100.0 for tt in target_tokens), default=0.0) < 0.78
                ]
                coverage = (len(query_tok_set) - len(truly_unmatched)) / max(1, len(query_tok_set))
                score = (0.35 * ratio + 0.30 * pk_ratio + 0.35 * tset) * (0.45 + 0.55 * coverage)
                if len(truly_unmatched) > 0 and len(query_tok_set) >= 2:
                    # Strong penalty when user states an explicit qualifier not present in SKU
                    score *= 0.68
                if score > 0.85:
                    reason = "phonetic_fuzzy"
            if weight_hint:
                wh = weight_hint.replace("kilo", "kg").replace("liter", "l").replace("litre", "l")
                if wh in name_clean.replace(" ", ""):
                    score = min(1.0, score + 0.06)
            if score > best:
                best = score

        matches.append(
            CandidateMatch(
                sku=sku,
                name=name,
                price=float(p.get("price", 0)),
                score=round(best, 4),
                reason=reason,
            )
        )

    matches.sort(key=lambda m: m.score, reverse=True)
    return matches[:top_k]


def _detect_payment(roman: str) -> tuple[str, bool, float]:
    # Handle explicit override ("cash nahi upi" / "udhaar nahi cash")
    pay_override = re.search(
        r"\b(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\s+nahi(?:\s+\w+){0,2}?\s+(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\b",
        roman,
    )
    if pay_override:
        new_pay = pay_override.group(2)
        if new_pay in PAYMENT_KEYWORDS["upi"]:
            return "upi", True, 0.96
        if new_pay in PAYMENT_KEYWORDS["udhaar"]:
            return "udhaar", True, 0.96
        return "cash", True, 0.96

    tokens = set(roman.split())
    if tokens & PAYMENT_KEYWORDS["upi"]:
        return "upi", True, 0.97
    if tokens & PAYMENT_KEYWORDS["udhaar"] or re.search(r"\b(baad me|likh)\b", roman):
        return "udhaar", True, 0.95
    if tokens & PAYMENT_KEYWORDS["cash"]:
        return "cash", True, 0.97
    # Default cash when omitted (high confidence unless ambiguous context cues exist)
    return "cash", False, 0.90


def _split_qty_subclauses(clause: str) -> list[str]:
    """Split a clause with multiple inline quantities like '1 suji 1 besan' into separate segments."""
    num_pat = (
        r"(?:\d+|ek|do|teen|char|chaar|paanch|panch|chhe|chhah|saat|aath|nau|das|"
        r"gyarah|barah|pandrah|bees|pachis|tees|pachas|sau|aadha|adha|dedh|dhai|sava)"
    )
    tokens = clause.split()
    if not tokens:
        return []
    segments: list[list[str]] = [[]]
    for i, tok in enumerate(tokens):
        is_num = bool(re.fullmatch(num_pat, tok))
        prev_tok = tokens[i - 1] if i > 0 else ""
        # Start a new item chunk when a quantity appears after at least one non-filler item word
        if (
            is_num
            and segments[-1]
            and any(t not in FILLER_WORDS and t not in UNIT_WORDS and not re.fullmatch(num_pat, t) for t in segments[-1])
            and prev_tok not in {"nahi", "sorry"}
        ):
            segments.append([tok])
        else:
            segments[-1].append(tok)
    return [" ".join(seg) for seg in segments if seg]


def _extract_qty_and_phrase(segment: str) -> tuple[int, str, str | None]:
    tokens = segment.split()
    idx = 0
    qty_val: float | None = None
    dozen_mult = 1
    unit_hint: str | None = None

    if idx < len(tokens):
        tok = tokens[idx]
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            qty_val = float(tok)
            idx += 1
        elif tok in NUMBER_WORDS:
            qty_val = NUMBER_WORDS[tok]
            idx += 1

    if idx < len(tokens) and tokens[idx] in DOZEN_WORDS:
        dozen_mult = 12
        idx += 1

    if idx < len(tokens) and tokens[idx] in UNIT_WORDS:
        u = tokens[idx]
        if u in {"kilo", "kg", "kgs", "gram", "gm", "gms", "liter", "litre", "ltr", "ml"} and qty_val is not None:
            unit_hint = f"{qty_val:g}{u}"
        idx += 1

    if idx < len(tokens) and tokens[idx] in DOZEN_WORDS:
        dozen_mult = 12
        idx += 1

    remaining = [t for t in tokens[idx:] if t not in {"ka", "ki", "ke"}]
    if qty_val is None:
        final_qty = 12 if dozen_mult == 12 else 1
    elif unit_hint:
        final_qty = max(1, int(round(qty_val)))
    else:
        final_qty = max(1, int(round(qty_val * dozen_mult)))
    return final_qty, " ".join(remaining).strip(), unit_hint


def _adjust_pack_qty(qty: int, weight_hint: str | None, sku: str, sku_name: str) -> int:
    if not weight_hint:
        return qty
    name_l = sku_name.lower()
    # e.g. "paanch kilo Aashirvaad atta" -> sku is 5kg bag, qty should be 1
    m_kg = re.search(r"(\d+)\s*kg\b", name_l)
    if m_kg and ("kilo" in weight_hint or "kg" in weight_hint):
        pack_kg = int(m_kg.group(1))
        if pack_kg > 1 and qty == pack_kg:
            return 1
        if pack_kg > 1 and qty < pack_kg:
            return 1
    # e.g. "aadha kilo poha" -> 500g pack = qty 1
    if "500g" in name_l and weight_hint.startswith("0.5"):
        return 1
    return qty


def parse_tier1(
    utterance: str,
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
) -> Tier1ParseResult:
    roman = transliterate_devanagari(utterance).lower()
    roman = roman.replace("-", " ")
    roman = re.sub(r"['\"?!.;]+", " , ", roman)
    roman = re.sub(r"\s+", " ", roman).strip()

    # 1. Detect payment mode
    payment, payment_explicit, pay_conf = _detect_payment(roman)

    # 2. Apply corrections cleanly before parsing clauses
    # Payment override
    roman = re.sub(
        r"\b(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\s+nahi(?:\s+\w+){0,2}?\s+(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\b",
        " ",
        roman,
    )
    # Customer override ("sharma ji nahi gupta aunty")
    cust_override = re.search(
        r"\b([a-z]+(?:\s+(?:ji|bhai|aunty|uncle|didi)))\s+nahi\s+([a-z]+(?:\s+(?:ji|bhai|aunty|uncle|didi)))\b",
        roman,
    )
    forced_customer_phrase: str | None = None
    if cust_override:
        forced_customer_phrase = cust_override.group(2)
        roman = roman.replace(cust_override.group(0), cust_override.group(2))

    # Quantity corrections ("teen parle g, nahi nahi do hi", "do maggi, sorry ek hi maggi")
    corr_qty = re.compile(
        r"\b(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)\s+"
        r"([a-z0-9 ]+?)\s*(?:,|\s)+\s*(?:nahi nahi|sorry|galti se bola|galti se)\s+"
        r"(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)(?:\s+hi)?(?:\s+\2)?\b"
    )
    roman = corr_qty.sub(r"\3 \2", roman)
    corr_single = re.compile(
        r"\b(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)\s+"
        r"([a-z0-9]+)\s*(?:,|\s)+\s*nahi\s+"
        r"(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)(?:\s+hi)?(?:\s+\2)?\b"
    )
    roman = corr_single.sub(r"\3 \2", roman)

    # Item replacement ("ek surf excel nahi ariel packet")
    corr_item = re.compile(
        r"\b((?:\d+|ek|do|teen|char|chaar|paanch|panch)\s+)?([a-z]+(?:\s+[a-z]+)?)\s+nahi\s+(?!chahiye\b|dena\b|rakhna\b|nahi\b)([a-z]+(?:\s+[a-z]+)?)"
    )
    m_item = corr_item.search(roman)
    if m_item and not any(h in m_item.group(0) for h in ("ji", "aunty", "uncle", "bhai", "didi")):
        roman = corr_item.sub(f"{m_item.group(1) or ''}{m_item.group(3)}", roman, count=1)

    roman = re.sub(r"\s+", " ", roman).strip()

    # 3. Match customer candidates and strip matched customer phrase before SKU parsing
    cust_query = forced_customer_phrase or roman
    cust_candidates, matched_cust_span = match_customer_candidates(cust_query, customers, top_k=5)
    customer_id: str | None = None
    customer_name: str | None = None
    cust_conf = 0.95
    if payment == "udhaar":
        if cust_candidates and cust_candidates[0]["score"] >= 0.72:
            customer_id = cust_candidates[0]["id"]
            customer_name = cust_candidates[0]["name"]
            cust_conf = cust_candidates[0]["score"]
        else:
            cust_conf = 0.35  # udhaar detected without confident customer match -> escalate!
    elif cust_candidates and cust_candidates[0]["score"] >= 0.85:
        # Customer named in UPI/cash sentence ("Joshi uncle ne ... GPay kiya"): strip from item text, keep customer_id None
        pass

    text_for_items = roman
    if matched_cust_span:
        text_for_items = re.sub(rf"\b{re.escape(matched_cust_span)}\b", " ", text_for_items)
    # Strip payment & ledger phrasing
    text_for_items = re.sub(
        r"\b(ke khate me|ke naam|ke liye|ke ghar|udhaar me|udhaar|udhar|khata|khate|likh do|likhna|likho|baad me|baaki|gpay kiya|gpay|phonepe se|phonepe|paytm se|paytm|upi|cash|nagad|naqad)\b",
        " ",
        text_for_items,
    )
    text_for_items = re.sub(r"\s+", " ", text_for_items).strip()

    # Detect contextual/ambiguous clues that deserve Tier 2 inspection
    ambiguous_markers = (
        "woh", "wo", "wala", "wali", "kal jo", "wahi", "subah", "pooja",
        "bachhon", "sabzi", "nashte", "kapde", "bartan", "haath", "bathroom",
    )
    has_ambiguous_context = any(re.search(rf"\b{re.escape(m)}\b", roman) for m in ambiguous_markers)

    # 4. Split clauses and detect negations
    raw_clauses = [c.strip() for c in re.split(r"\s*(?:,|\baur\b|\band\b|&)\s*", text_for_items) if c.strip()]
    negated_phrases: list[str] = []
    positive_segments: list[str] = []

    for clause in raw_clauses:
        if any(trig in clause for trig in NEGATION_TRIGGERS) or re.search(r"\bbina\s+\w+", clause):
            cleaned = clause
            for trig in NEGATION_TRIGGERS:
                cleaned = cleaned.replace(trig, " ")
            cleaned = re.sub(r"\bbina\b", " ", cleaned)
            cleaned = " ".join(t for t in cleaned.split() if t not in FILLER_WORDS)
            if cleaned:
                negated_phrases.append(cleaned)
            continue

        clause_clean = re.sub(
            r"\b(de do|dena|dijiye|bhej do|bhej dena|kar diya|kar raha hu|rakho|rakhna|kiya|se|ko|ne|me|pe|ka|ki|ke)\b",
            " ",
            clause,
        )
        clause_clean = re.sub(r"\s+", " ", clause_clean).strip()
        if not clause_clean:
            continue
        positive_segments.extend(_split_qty_subclauses(clause_clean))

    # 5. Match each segment to catalog or unknown_items
    sku_to_product = {(p.get("sku") or p.get("id")): p for p in products}
    parsed_items: list[dict[str, Any]] = []
    unknown_items: list[str] = []
    candidate_pool: dict[str, dict[str, Any]] = {}
    item_confidences: list[float] = []

    for seg in positive_segments:
        qty, phrase, weight_hint = _extract_qty_and_phrase(seg)
        cleaned_tokens = [t for t in phrase.split() if t not in FILLER_WORDS]
        phrase_clean = " ".join(cleaned_tokens).strip()
        if not phrase_clean:
            continue

        top_matches = score_phrase_against_products(phrase_clean, products, weight_hint=weight_hint, top_k=5)
        for m in top_matches:
            if m.sku not in candidate_pool or m.score > candidate_pool[m.sku]["score"]:
                p_doc = sku_to_product[m.sku]
                candidate_pool[m.sku] = {
                    "sku": m.sku,
                    "name": m.name,
                    "aliases": p_doc.get("aliases", []),
                    "price": m.price,
                    "score": m.score,
                }

        if not top_matches or top_matches[0].score < 0.62:
            unknown_items.append(phrase_clean)
            # Flag borderline scores so Tier 2 can double check
            item_confidences.append(0.55 if (top_matches and top_matches[0].score >= 0.45) else 0.85)
            continue

        best = top_matches[0]
        # Check close runner-up ambiguity (e.g., generic "chai patti" matching Tata Tea vs Red Label)
        second = top_matches[1] if len(top_matches) > 1 else None
        score_adj = best.score
        if second and (best.score - second.score) < 0.05 and best.score < 0.90:
            score_adj = min(score_adj, 0.72)

        final_qty = _adjust_pack_qty(qty, weight_hint, best.sku, best.name)
        parsed_items.append({
            "sku": best.sku,
            "name": best.name,
            "qty": final_qty,
            "price": best.price,
            "line_total": round(best.price * final_qty, 2),
            "confidence": round(score_adj, 4),
            "match_reason": best.reason,
        })
        item_confidences.append(score_adj)

    # 6. Apply negations
    if negated_phrases:
        neg_skus: set[str] = set()
        for neg_phrase in negated_phrases:
            neg_matches = score_phrase_against_products(neg_phrase, products, top_k=2)
            if neg_matches and neg_matches[0].score >= 0.60:
                neg_skus.add(neg_matches[0].sku)
        parsed_items = [it for it in parsed_items if it["sku"] not in neg_skus]

    # Deduplicate same SKU by summing qty
    merged: dict[str, dict[str, Any]] = {}
    for it in parsed_items:
        sku = it["sku"]
        if sku in merged:
            merged[sku]["qty"] += it["qty"]
            merged[sku]["line_total"] = round(merged[sku]["price"] * merged[sku]["qty"], 2)
            merged[sku]["confidence"] = min(merged[sku]["confidence"], it["confidence"])
        else:
            merged[sku] = it
    final_items = list(merged.values())

    # Include top fallback candidates if pool is small (for Tier 2 LLM disambiguation)
    if len(candidate_pool) < 10:
        broad = score_phrase_against_products(text_for_items or roman, products, top_k=10)
        for m in broad:
            if m.sku not in candidate_pool:
                p_doc = sku_to_product[m.sku]
                candidate_pool[m.sku] = {
                    "sku": m.sku,
                    "name": m.name,
                    "aliases": p_doc.get("aliases", []),
                    "price": m.price,
                    "score": m.score,
                }

    items_conf = min(item_confidences) if item_confidences else (0.30 if not unknown_items else 0.85)
    if has_ambiguous_context:
        items_conf = min(items_conf, 0.58)

    field_confidences = {
        "items": round(items_conf, 4),
        "payment": round(pay_conf, 4),
        "customer": round(cust_conf, 4),
    }
    min_conf = round(min(field_confidences.values()), 4)

    candidate_list = sorted(candidate_pool.values(), key=lambda c: c["score"], reverse=True)[:12]

    return Tier1ParseResult(
        items=final_items,
        payment=payment,
        customer_id=customer_id,
        customer_name=customer_name,
        unknown_items=unknown_items,
        confidence=min_conf,
        field_confidences=field_confidences,
        candidate_skus=candidate_list,
        candidate_customers=cust_candidates,
        normalized_utterance=roman,
        signals={
            "has_ambiguous_context": has_ambiguous_context,
            "payment_explicit": payment_explicit,
            "negated_phrases": negated_phrases,
        },
    )
