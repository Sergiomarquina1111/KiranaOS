"""End-to-end Dukaan Copilot orchestration shared by HTTP routes and eval harness."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.llm import LLMGateway
from app.core.tenancy import ShopStore
from app.services.agent.executor import execute_plan
from app.services.agent.groundedness import check_groundedness
from app.services.agent.planner import PlannerMode, plan_agent_run
from app.services.agent.renderer import render_answer_from_trace, rephrase_with_groundedness


def run_agent_chat(
    store: ShopStore,
    question: str,
    gateway: LLMGateway | None = None,
    force_deterministic: bool = False,
    per_run_timeout_s: float = 10.0,
    allow_llm_rephrase: bool = False,
    planner_mode: PlannerMode = "cascade",
    threshold: float | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    customers = store.list_customers()
    customer_names = [str(c.get("name", "")) for c in customers if c.get("name")]

    run_id = f"run-{uuid.uuid4().hex[:12]}"
    ts = datetime.now(timezone.utc).isoformat()

    plan, plan_meta, rejected_tools, cascade_info = plan_agent_run(
        question=question,
        customer_names=customer_names,
        gateway=gateway,
        force_deterministic=force_deterministic,
        mode=planner_mode,
        threshold=threshold,
    )
    tool_trace, action_cards = execute_plan(
        store=store,
        plan=plan,
        run_id=run_id,
        per_run_timeout_s=per_run_timeout_s,
    )
    answer, citations = render_answer_from_trace(
        question=question,
        intent=plan.intent,
        tool_trace=tool_trace,
        action_cards=action_cards,
    )

    rephrased_used = False
    if allow_llm_rephrase and not force_deterministic and plan_meta.provider not in {"fallback", "guardrail"}:
        answer, rephrased_used = rephrase_with_groundedness(
            question=question,
            draft_answer=answer,
            tool_trace=tool_trace,
            intent=plan.intent,
            gateway=gateway,
            known_names=customer_names,
        )

    groundedness = check_groundedness(
        answer=answer,
        tool_trace=tool_trace,
        intent=plan.intent,
        known_names=customer_names,
    )
    total_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    run_doc = {
        "id": run_id,
        "run_id": run_id,
        "shop_id": store.uid,
        "ts": ts,
        "question": question,
        "intent": plan.intent,
        "planned_calls": [c.model_dump() for c in plan.tool_calls],
        "rejected_tools": rejected_tools,
        "tool_trace": tool_trace,
        "action_cards": action_cards,
        "citations": citations,
        "answer": answer,
        "rephrased_with_llm": rephrased_used,
        "groundedness": groundedness,
        "cascade": cascade_info,
        "planner_meta": {
            "provider": plan_meta.provider,
            "model": plan_meta.model,
            "used_fallback": plan_meta.used_fallback,
            "schema_failed": plan_meta.schema_failed,
            "fallback_reason": plan_meta.fallback_reason,
            "from_cache": plan_meta.from_cache,
            "latency_ms": plan_meta.latency_ms,
            "tokens_in": plan_meta.tokens_in,
            "tokens_out": plan_meta.tokens_out,
            "est_cost_usd": plan_meta.est_cost_usd,
        },
        "latency_ms": total_latency_ms,
    }
    return store.save_agent_run(run_doc, action_cards)
