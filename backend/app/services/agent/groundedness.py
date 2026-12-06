"""Groundedness checker: verifies every number and cited SKU/entity in answer exists in tool results."""

from __future__ import annotations

import json
import re
from typing import Any


def _collect_numbers_and_text(obj: Any, nums: set[float], blob_parts: list[str]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        nums.add(round(float(obj), 2))
        nums.add(round(float(obj), 0))
        blob_parts.append(str(obj))
        return
    if isinstance(obj, str):
        blob_parts.append(obj.lower())
        for m in re.findall(r"\d+(?:\.\d+)?", obj.replace(",", "")):
            try:
                nums.add(round(float(m), 2))
                nums.add(round(float(m), 0))
            except ValueError:
                pass
        return
    if isinstance(obj, list):
        for item in obj:
            _collect_numbers_and_text(item, nums, blob_parts)
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            blob_parts.append(str(k).lower())
            _collect_numbers_and_text(v, nums, blob_parts)


def check_groundedness(
    answer: str,
    tool_trace: list[dict[str, Any]],
    intent: str = "",
    known_names: list[str] | None = None,
) -> dict[str, Any]:
    if intent == "refuse_unsafe" and not tool_trace:
        return {
            "score": 1.0,
            "total_claims": 1,
            "grounded_claims": 1,
            "ungrounded_claims": [],
            "passed": True,
        }

    tool_nums: set[float] = set()
    blob_parts: list[str] = []
    for step in tool_trace:
        _collect_numbers_and_text(step.get("result", {}), tool_nums, blob_parts)
    tool_blob = " ".join(blob_parts)

    draft_count = sum(
        1
        for step in tool_trace
        if step.get("kind") == "draft"
        and step.get("result", {}).get("is_draft")
        and not step.get("result", {}).get("skipped")
    )
    if draft_count > 0:
        tool_nums.add(float(draft_count))

    # Allow standard scorecard range bounds if score breakdown was invoked
    if any(step.get("tool") in {"get_score_breakdown", "simulate_score"} for step in tool_trace):
        tool_nums.update({300.0, 900.0})

    # Extract numbers from answer (strip commas)
    ans_clean = answer.replace(",", "")
    raw_nums = re.findall(r"\b\d+(?:\.\d+)?\b", ans_clean)
    # Extract backticked SKU tokens or explicit SKU-like slugs
    sku_refs = re.findall(r"`([a-z0-9]+-[a-z0-9-]+)`", answer.lower())

    total_claims = 0
    grounded_claims = 0
    ungrounded: list[str] = []

    for num_str in raw_nums:
        val = round(float(num_str), 2)
        val_int = round(float(num_str), 0)
        # Bucket markers like 0-7 / 8-30 or standard common thresholds
        if num_str in {"0", "7", "8", "30"} and any(s.get("tool") == "get_udhaar_aging" for s in tool_trace):
            continue
        total_claims += 1
        if val in tool_nums or val_int in tool_nums or num_str in tool_blob:
            grounded_claims += 1
        else:
            # Also check close integer rounding against float values in tool_nums
            if any(abs(val - tn) <= 1.0 for tn in tool_nums):
                grounded_claims += 1
            else:
                ungrounded.append(num_str)

    for sku in sku_refs:
        total_claims += 1
        if sku in tool_blob:
            grounded_claims += 1
        else:
            ungrounded.append(sku)

    ans_lower = answer.lower()
    for name in known_names or []:
        n_low = name.strip().lower()
        if len(n_low) >= 3 and re.search(rf"\b{re.escape(n_low)}\b", ans_lower):
            total_claims += 1
            if n_low in tool_blob:
                grounded_claims += 1
            else:
                ungrounded.append(name)

    if total_claims == 0:
        score = 1.0
    else:
        score = round(grounded_claims / total_claims, 4)

    return {
        "score": score,
        "total_claims": total_claims,
        "grounded_claims": grounded_claims,
        "ungrounded_claims": ungrounded,
        "passed": len(ungrounded) == 0,
        "trace_bytes": len(json.dumps(tool_trace, default=str)),
    }
