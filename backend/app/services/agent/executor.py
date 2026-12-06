"""Agent executor: runs validated read/draft tools with timeout, trace, and signed action cards."""

from __future__ import annotations

import time
import uuid
from typing import Any

from app.core.tenancy import ShopStore
from app.services.agent.guardrails import issue_confirmation_token
from app.services.agent.planner import MAX_TOOL_CALLS, AgentPlanSchema
from app.services.agent.sanitizer import sanitize_tool_payload, wrap_untrusted_tool_data
from app.services.tools.registry import TOOL_REGISTRY


def execute_plan(
    store: ShopStore,
    plan: AgentPlanSchema,
    run_id: str,
    per_run_timeout_s: float = 10.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    t_start = time.perf_counter()
    tool_trace: list[dict[str, Any]] = []
    action_cards: list[dict[str, Any]] = []

    for call in plan.tool_calls[:MAX_TOOL_CALLS]:
        if (time.perf_counter() - t_start) > per_run_timeout_s:
            tool_trace.append({
                "tool": call.tool,
                "args": call.args,
                "error": "per_run_timeout_exceeded",
                "latency_ms": 0.0,
                "is_draft": False,
            })
            break

        spec = TOOL_REGISTRY.get(call.tool)
        if spec is None:
            continue

        t0 = time.perf_counter()
        validated_args = spec.args_schema.model_validate(call.args or {})
        raw_result = spec.fn(store, validated_args)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        sanitized_result = sanitize_tool_payload(raw_result)
        wrapped = wrap_untrusted_tool_data(call.tool, raw_result)

        tool_trace.append({
            "tool": call.tool,
            "kind": spec.kind,
            "args": validated_args.model_dump(),
            "result": sanitized_result,
            "untrusted_wrapped": wrapped,
            "latency_ms": elapsed_ms,
        })

        if spec.kind == "draft" and raw_result.get("is_draft") and not raw_result.get("skipped"):
            action_id = f"act-{uuid.uuid4().hex[:12]}"
            token, expires_at = issue_confirmation_token(
                uid=store.uid,
                action_id=action_id,
                action_type=raw_result["action_type"],
                payload=raw_result["payload"],
            )
            action_cards.append({
                "action_id": action_id,
                "run_id": run_id,
                "action_type": raw_result["action_type"],
                "title": sanitize_tool_payload(raw_result["title"]),
                "summary": sanitize_tool_payload(raw_result["summary"]),
                "payload": raw_result["payload"],
                "confirmation_token": token,
                "expires_at": expires_at,
                "status": "draft",
            })

    return tool_trace, action_cards
