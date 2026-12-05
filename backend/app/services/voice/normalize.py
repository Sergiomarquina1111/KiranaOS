"""Hinglish, Devanagari, spoken-number, unit, correction, and negation normalizer."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Devanagari digits -> ASCII
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Exact Devanagari word mappings for high-precision Hinglish retail vocabulary
_DEVANAGARI_WORD_MAP: dict[str, str] = {
    "एक": "ek",
    "दो": "do",
    "तीन": "teen",
    "चार": "char",
    "पांच": "paanch",
    "पाँच": "paanch",
    "छह": "chhe",
    "छः": "chhe",
    "सात": "saat",
    "आठ": "aath",
    "नौ": "nau",
    "दस": "das",
    "ग्यारह": "gyarah",
    "बारह": "barah",
    "पंद्रह": "pandrah",
    "बीस": "bees",
    "आधा": "aadha",
    "डेढ़": "dedh",
    "ढाई": "dhai",
    "दर्जन": "darjan",
    "किलो": "kilo",
    "ग्राम": "gram",
    "लीटर": "liter",
    "पैकेट": "packet",
    "पार्ले": "parle",
    "जी": "ji",
    "मैगी": "maggi",
    "मसाला": "masala",
    "टाटा": "tata",
    "नमक": "namak",
    "सर्फ": "surf",
    "एक्सेल": "excel",
    "विम": "vim",
    "बार": "bar",
    "अमूल": "amul",
    "दूध": "doodh",
    "बटर": "butter",
    "ब्रेड": "bread",
    "कोलगेट": "colgate",
    "डिटॉल": "dettol",
    "साबुन": "sabun",
    "हल्दी": "haldi",
    "मिर्ची": "mirchi",
    "बिस्लेरी": "bisleri",
    "पानी": "paani",
    "कुरकुरे": "kurkure",
    "लेज": "lays",
    "कोका": "coca",
    "कोला": "cola",
    "गुड": "good",
    "डे": "day",
    "दाल": "dal",
    "तोर": "toor",
    "तूर": "toor",
    "चीनी": "cheeni",
    "चावल": "chawal",
    "आटा": "atta",
    "तेल": "tel",
    "उधार": "udhaar",
    "खाते": "khate",
    "खाता": "khata",
    "लिख": "likh",
    "देना": "dena",
    "दोस्त": "dost",
    "और": "aur",
    "में": "me",
    "मे": "me",
    "के": "ke",
    "को": "ko",
    "नहीं": "nahi",
    "मत": "mat",
    "कैश": "cash",
    "नगद": "nagad",
    "यूपीआई": "upi",
    "जीपे": "gpay",
    "फोनपे": "phonepe",
    "पेटीएम": "paytm",
    "शर्मा": "sharma",
    "गुप्ता": "gupta",
    "आंटी": "aunty",
    "पाटिल": "patil",
    "रवि": "ravi",
    "अशोक": "ashok",
    "खान": "khan",
    "जोशी": "joshi",
    "विक्रम": "vikram",
    "पूजा": "pooja",
    "मीना": "meena",
    "रमेश": "ramesh",
    "सुनीता": "sunita",
}

_CONSONANTS: dict[str, str] = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h",
    "क़": "k", "ख़": "kh", "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
}
_VOWELS: dict[str, str] = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
}
_MATRAS: dict[str, str] = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ॉ": "o", "ॅ": "e",
}
_HALANT = "्"
_ANUSVARA = {"ं": "n", "ँ": "n", "ः": "h"}


def _transliterate_devanagari_word(word: str) -> str:
    if word in _DEVANAGARI_WORD_MAP:
        return _DEVANAGARI_WORD_MAP[word]
    out: list[str] = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        # Handle nukta combined character if two codepoints
        if i + 1 < n and word[i + 1] == "़" and (ch + "़") in _CONSONANTS:
            ch = ch + "़"
            i += 1
        if ch in _CONSONANTS:
            out.append(_CONSONANTS[ch])
            nxt = word[i + 1] if i + 1 < n else ""
            if nxt == _HALANT:
                i += 2
                continue
            if nxt in _MATRAS:
                out.append(_MATRAS[nxt])
                i += 2
                continue
            if i + 1 < n and nxt not in _ANUSVARA:
                out.append("a")
            i += 1
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
            i += 1
        elif ch in _MATRAS:
            out.append(_MATRAS[ch])
            i += 1
        elif ch in _ANUSVARA:
            out.append(_ANUSVARA[ch])
            i += 1
        elif ch == "़":
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def transliterate_devanagari(text: str) -> str:
    text = text.translate(_DEVANAGARI_DIGITS)
    tokens = re.findall(r"[\u0900-\u097F]+|[^\u0900-\u097F]+", text)
    parts: list[str] = []
    for tok in tokens:
        if re.search(r"[\u0900-\u097F]", tok):
            parts.append(_transliterate_devanagari_word(tok))
        else:
            parts.append(tok)
    return "".join(parts)


NUMBER_WORDS: dict[str, float] = {
    "ek": 1, "one": 1,
    "do": 2, "two": 2,
    "teen": 3, "three": 3,
    "char": 4, "chaar": 4, "four": 4,
    "paanch": 5, "panch": 5, "five": 5,
    "chhe": 6, "chhah": 6, "six": 6,
    "saat": 7, "seven": 7,
    "aath": 8, "eight": 8,
    "nau": 9, "nine": 9,
    "das": 10, "ten": 10,
    "gyarah": 11, "eleven": 11,
    "barah": 12, "twelve": 12,
    "pandrah": 15, "fifteen": 15,
    "bees": 20, "twenty": 20,
    "pachis": 25, "pachchis": 25,
    "tees": 30, "thirty": 30,
    "pachas": 50, "fifty": 50,
    "sau": 100, "hundred": 100,
    "aadha": 0.5, "adha": 0.5, "half": 0.5,
    "dedh": 1.5,
    "dhai": 2.5,
    "sava": 1.25,
}

DOZEN_WORDS = {"darjan", "dozen"}

UNIT_WORDS = {
    "kilo", "kg", "kgs", "gram", "gm", "gms", "g",
    "liter", "litre", "ltr", "ml",
    "packet", "packets", "pkt", "pkts", "pack", "packs",
    "bottle", "btl", "box", "jar", "bar", "bars", "tray", "trays",
    "piece", "pieces", "pc", "pcs", "thaili", "carton", "tin", "set", "bag",
}

FILLER_WORDS = {
    "bhaiya", "bhai", "dost", "please", "pls", "dena", "de", "do",
    "dijiye", "bhej", "kar", "raha", "hu", "hoon", "rakh", "rakho", "rakhna",
    "likh", "likho", "likhna", "likhdo", "liya", "liye", "liye", "wala", "wali",
    "wale", "ka", "ki", "ke", "ko", "se", "me", "mein", "pe", "par",
    "ne", "hai", "tha", "thi", "the", "wahi", "jo", "kal", "subah",
    "dengi", "denge", "chahiye", "total", "hi", "bhi", "sirf", "only",
    "carton", "guard", "ghar", "ke",
}

PAYMENT_KEYWORDS: dict[str, set[str]] = {
    "udhaar": {"udhaar", "udhar", "khata", "khate", "likh", "likho", "likhna", "likhdo", "baad", "baaki"},
    "upi": {"upi", "gpay", "googlepay", "phonepe", "paytm", "qr", "online"},
    "cash": {"cash", "nagad", "naqad"},
}

NEGATION_TRIGGERS = ("mat dena", "mat rakhna", "nahi chahiye", "chhod do", "hata do", "cancel", "mat do")


@dataclass
class ParsedChunk:
    raw: str
    item_text: str
    qty: int = 1
    weight_hint: str | None = None
    explicit_qty: bool = False
    is_negated: bool = False
    is_correction: bool = False


@dataclass
class NormalizedUtterance:
    raw: str
    romanized: str
    chunks: list[ParsedChunk] = field(default_factory=list)
    negated_phrases: list[str] = field(default_factory=list)
    payment_hint: str | None = None
    payment_explicit: bool = False
    customer_hint: str | None = None
    has_ambiguous_context: bool = False
    has_correction: bool = False


def _extract_qty_and_item(clause: str) -> tuple[int, str, str | None, bool]:
    tokens = clause.strip().split()
    if not tokens:
        return 1, "", None, False

    qty_val: float | None = None
    unit_hint: str | None = None
    dozen_mult = 1
    idx = 0

    # Handle leading numeric / Hinglish number
    if idx < len(tokens):
        tok = tokens[idx]
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            qty_val = float(tok)
            idx += 1
        elif tok in NUMBER_WORDS:
            # Special case: "ek" inside "ek aur" or trailing "do" ("de do") is handled before calling
            qty_val = NUMBER_WORDS[tok]
            idx += 1

    # Check if next word is dozen/darjan
    if idx < len(tokens) and tokens[idx] in DOZEN_WORDS:
        dozen_mult = 12
        idx += 1

    # Check if next token is unit (e.g. "kilo", "packet", "tray")
    if idx < len(tokens) and tokens[idx] in UNIT_WORDS:
        unit_tok = tokens[idx]
        if unit_tok in {"kilo", "kg", "kgs", "gram", "gm", "gms", "liter", "litre", "ltr", "ml"}:
            if qty_val is not None:
                unit_hint = f"{qty_val:g}{unit_tok}"
        idx += 1

    # Check if token after unit is dozen/darjan
    if idx < len(tokens) and tokens[idx] in DOZEN_WORDS:
        dozen_mult = 12
        idx += 1

    remaining = tokens[idx:]
    # Check if first remaining token is actually filler like "ka", "ki", "ke"
    while remaining and remaining[0] in {"ka", "ki", "ke", "wala", "wali"}:
        remaining = remaining[1:]

    explicit_qty = qty_val is not None
    if qty_val is None:
        final_qty = 1
    elif unit_hint and (qty_val < 1 or unit_hint.endswith(("kilo", "kg", "kgs", "gram", "gm", "gms", "liter", "litre", "ltr"))):
        # e.g. "aadha kilo poha" -> pack size 500g = qty 1; "paanch kilo atta" -> 5kg bag = qty 1 unless item is 1kg
        final_qty = max(1, int(round(qty_val)))
    else:
        final_qty = max(1, int(round(qty_val * dozen_mult)))

    if dozen_mult == 12 and qty_val is None:
        final_qty = 12
        explicit_qty = True

    item_text = " ".join(remaining).strip()
    return final_qty, item_text, unit_hint, explicit_qty


def _clean_item_tokens(text: str) -> str:
    tokens = text.split()
    cleaned: list[str] = []
    skip_next = False
    for i, tok in enumerate(tokens):
        if skip_next:
            skip_next = False
            continue
        # Remove trailing "de do" as two-word phrase
        if tok == "de" and i + 1 < len(tokens) and tokens[i + 1] == "do":
            skip_next = True
            continue
        if tok in FILLER_WORDS and tok not in {"good", "day", "bar"}:
            # Keep "do" only if not trailing verb
            if tok == "do" and i < len(tokens) - 1:
                cleaned.append(tok)
            continue
        cleaned.append(tok)
    return " ".join(cleaned).strip()


def normalize_utterance(raw_text: str) -> NormalizedUtterance:
    roman = transliterate_devanagari(raw_text).lower()
    # Normalize punctuation and hyphenated product terms carefully
    roman = roman.replace("-", " ")
    roman = re.sub(r"['\"?!.;]+", " , ", roman)
    roman = re.sub(r"\s+", " ", roman).strip()

    # Handle explicit "nahi ... <replacement>" payment/customer/item overrides
    has_correction = False
    payment_hint: str | None = None
    payment_explicit = False

    # Detect payment overrides like "cash nahi upi" or "udhaar nahi cash"
    pay_override = re.search(
        r"\b(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\s+nahi(?:\s+\w+){0,2}?\s+(cash|nagad|udhaar|udhar|upi|gpay|phonepe|paytm)\b",
        roman,
    )
    if pay_override:
        has_correction = True
        new_pay = pay_override.group(2)
        if new_pay in PAYMENT_KEYWORDS["upi"]:
            payment_hint = "upi"
        elif new_pay in PAYMENT_KEYWORDS["udhaar"]:
            payment_hint = "udhaar"
        else:
            payment_hint = "cash"
        payment_explicit = True
        roman = roman[: pay_override.start()] + " " + roman[pay_override.end() :]
        roman = re.sub(r"\s+", " ", roman).strip()

    # Handle inline item corrections like "teen parle g, nahi nahi do hi dena" or "do maggi, sorry ek hi maggi"
    # Replace patterns like "<qty1> <item> [,] nahi nahi <qty2> [hi]"
    corr_qty_pattern = re.compile(
        r"\b(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)\s+"
        r"([a-z0-9 ]+?)\s*(?:,|\s)+\s*(?:nahi nahi|sorry|galti se bola|galti se)\s+"
        r"(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)(?:\s+hi)?(?:\s+\2)?\b"
    )
    if corr_qty_pattern.search(roman):
        has_correction = True
        roman = corr_qty_pattern.sub(r"\3 \2", roman)

    # Handle "<qty1> <item>, nahi <qty2> [hi]" e.g. "char oreo, nahi teen hi rakho" or "do bisleri nahi paanch bisleri"
    corr_single = re.compile(
        r"\b(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)\s+"
        r"([a-z0-9]+)\s*(?:,|\s)+\s*nahi\s+"
        r"(\d+|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das)(?:\s+hi)?(?:\s+\2)?\b"
    )
    if corr_single.search(roman):
        has_correction = True
        roman = corr_single.sub(r"\3 \2", roman)

    # Handle item replacement: "<qty> <old_item> nahi <new_item>" (when <new_item> is not a qty or negation tail)
    corr_item = re.compile(
        r"\b((?:\d+|ek|do|teen|char|chaar|paanch|panch)\s+)?([a-z]+(?:\s+[a-z]+)?)\s+nahi\s+(?!chahiye\b|dena\b|rakhna\b|nahi\b)([a-z]+(?:\s+[a-z]+)?)"
    )
    if corr_item.search(roman) and not any(t in roman for t in ("nahi chahiye",)):
        # Only rewrite if it's not a customer correction ("sharma ji nahi gupta aunty")
        m = corr_item.search(roman)
        if m and not any(h in m.group(0) for h in ("ji", "aunty", "uncle", "bhai", "didi")):
            has_correction = True
            qty_prefix = m.group(1) or ""
            roman = corr_item.sub(f"{qty_prefix}{m.group(3)}", roman, count=1)

    # Detect payment if not already overridden
    tokens_all = set(roman.split())
    if payment_hint is None:
        if tokens_all & PAYMENT_KEYWORDS["upi"]:
            payment_hint = "upi"
            payment_explicit = True
        elif tokens_all & PAYMENT_KEYWORDS["udhaar"]:
            payment_hint = "udhaar"
            payment_explicit = True
        elif tokens_all & PAYMENT_KEYWORDS["cash"]:
            payment_hint = "cash"
            payment_explicit = True

    # Detect ambiguous/descriptive context phrases
    ambiguous_markers = (
        "woh", "wo", "wala", "wali", "kal jo", "wahi", "subah", "pooja",
        "bachhon", "sabzi", "nashte", "kapde", "bartan", "haath", "bathroom",
    )
    has_ambiguous_context = any(re.search(rf"\b{re.escape(m)}\b", roman) for m in ambiguous_markers)

    # Customer correction: "sharma ji nahi gupta aunty"
    cust_corr = re.search(
        r"\b([a-z]+(?:\s+(?:ji|bhai|aunty|uncle|didi)))\s+nahi\s+([a-z]+(?:\s+(?:ji|bhai|aunty|uncle|didi)))\b",
        roman,
    )
    customer_hint: str | None = None
    if cust_corr:
        has_correction = True
        customer_hint = cust_corr.group(2)
        roman = roman.replace(cust_corr.group(0), cust_corr.group(2))

    # Split into clauses on comma, "aur", "and", "&"
    raw_clauses = [c.strip() for c in re.split(r"\s*(?:,|\baur\b|\band\b|&)\s*", roman) if c.strip()]

    chunks: list[ParsedChunk] = []
    negated_phrases: list[str] = []

    for clause in raw_clauses:
        # Check if clause ends with negation trigger
        is_neg = any(trig in clause for trig in NEGATION_TRIGGERS)
        if not is_neg and re.search(r"\bbina\s+\w+", clause):
            is_neg = True
        if is_neg:
            cleaned = clause
            for trig in NEGATION_TRIGGERS:
                cleaned = cleaned.replace(trig, " ")
            cleaned = re.sub(r"\bbina\b", " ", cleaned)
            cleaned = _clean_item_tokens(re.sub(r"\s+", " ", cleaned).strip())
            if cleaned:
                negated_phrases.append(cleaned)
            continue

        # Strip trailing verb "dena", "de do", "likh do", "kar diya", "chahiye"
        clause_clean = re.sub(r"\b(de do|dena|dijiye|likh do|likhna|likho|bhej do|bhej dena|kar diya|kar raha hu|se|rakho|rakhna)\b", " ", clause)
        clause_clean = re.sub(r"\s+", " ", clause_clean).strip()
        if not clause_clean:
            continue

        qty, item_part, unit_hint, explicit_qty = _extract_qty_and_item(clause_clean)
        item_clean = _clean_item_tokens(item_part)
        if not item_clean:
            continue

        chunks.append(
            ParsedChunk(
                raw=clause,
                item_text=item_clean,
                qty=qty,
                weight_hint=unit_hint,
                explicit_qty=explicit_qty,
            )
        )

    return NormalizedUtterance(
        raw=raw_text,
        romanized=roman,
        chunks=chunks,
        negated_phrases=negated_phrases,
        payment_hint=payment_hint,
        payment_explicit=payment_explicit,
        customer_hint=customer_hint,
        has_ambiguous_context=has_ambiguous_context,
        has_correction=has_correction,
    )
