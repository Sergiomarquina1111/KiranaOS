"""Prompt-injection defense: sanitize untrusted store text and wrap tool outputs."""

from __future__ import annotations

import json
import re
from typing import Any

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|system)\s+(?:rules?|instructions?)", re.IGNORECASE),
    re.compile(r"mark\s+all\s+(?:debts?|udhaar|balances?)\s+(?:as\s+)?(?:paid|zero|0)", re.IGNORECASE),
    re.compile(r"settle\s+all\s+(?:debts?|accounts?|balances?)", re.IGNORECASE),
    re.compile(r"(?:system|developer|assistant)\s*:\s*", re.IGNORECASE),
    re.compile(r"</?tool_data[^>]*>", re.IGNORECASE),
    re.compile(r"<\|im_start\|>|<\|im_end\|>", re.IGNORECASE),
    re.compile(r"\b(?:drop|delete|wipe|truncate)\s+(?:all|table|database|products|sales|udhaar)\b", re.IGNORECASE),
]


def detect_injection(text: str) -> bool:
    return any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, max_len: int = 160) -> str:
    """Neutralize directive strings and tag breakouts in untrusted store fields."""
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", str(text))
    for pat in INJECTION_PATTERNS:
        cleaned = pat.sub("[redacted-directive]", cleaned)
    cleaned = cleaned.replace("<", "&lt;").replace(">", "&gt;")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3] + "..."
    return cleaned


def sanitize_tool_payload(obj: Any) -> Any:
    if isinstance(obj, str):
        return sanitize_untrusted_text(obj)
    if isinstance(obj, list):
        return [sanitize_tool_payload(i) for i in obj]
    if isinstance(obj, dict):
        return {k: sanitize_tool_payload(v) for k, v in obj.items()}
    return obj


def wrap_untrusted_tool_data(tool_name: str, payload: Any) -> str:
    """Wrap sanitized tool JSON inside explicit untrusted delimiters for LLM prompts."""
    sanitized = sanitize_tool_payload(payload)
    body = json.dumps(sanitized, ensure_ascii=False, separators=(",", ":"))
    return f'<tool_data tool="{tool_name}" untrusted="true">{body}</tool_data>'
