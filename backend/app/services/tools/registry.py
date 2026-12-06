"""Fixed typed tool registry (read-only + draft-only; zero direct mutation tools)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field

from app.services.tools.drafts import (
    draft_purchase_order,
    draft_whatsapp_reminder,
    propose_clearance_bundle,
)
from app.services.tools.inventory import (
    get_dead_stock_capital,
    get_inventory_velocity,
    get_ondc_quotes,
    get_stockout_forecast,
)
from app.services.tools.scoring import get_score_breakdown, simulate_score
from app.services.tools.udhaar import get_customer_ledger, get_udhaar_aging


class VelocityArgs(BaseModel):
    limit: int = Field(default=15, ge=1, le=60)
    days: int = Field(default=30, ge=1, le=90)


class StockoutArgs(BaseModel):
    horizon_days: int = Field(default=7, ge=1, le=30)


class DeadStockArgs(BaseModel):
    inactive_days: int = Field(default=21, ge=7, le=90)


class EmptyArgs(BaseModel):
    pass


class CustomerLedgerArgs(BaseModel):
    customer_query: str = Field(min_length=1, max_length=100)


class OndcQuotesArgs(BaseModel):
    skus: list[str] | None = None


class SimulateScoreArgs(BaseModel):
    actions: list[dict[str, Any]] | None = None


class DraftPOArgs(BaseModel):
    supplier: str | None = None
    skus: list[str] | None = None


class DraftReminderArgs(BaseModel):
    customer: str = ""
    tone: Literal["polite", "firm"] = "polite"
    language: Literal["hinglish", "hindi", "english"] = "hinglish"


class ClearanceBundleArgs(BaseModel):
    discount_pct: float = Field(default=20.0, ge=5.0, le=50.0)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    kind: Literal["read", "draft"]
    description: str
    args_schema: type[BaseModel]
    fn: Callable[..., dict[str, Any]]


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "get_inventory_velocity": ToolSpec(
        name="get_inventory_velocity",
        kind="read",
        description="Compute EWMA daily sales velocity and days of stock per SKU.",
        args_schema=VelocityArgs,
        fn=lambda store, args: get_inventory_velocity(store, limit=args.limit, days=args.days),
    ),
    "get_stockout_forecast": ToolSpec(
        name="get_stockout_forecast",
        kind="read",
        description="Identify SKUs at risk of stocking out within horizon_days and suggest reorder qty.",
        args_schema=StockoutArgs,
        fn=lambda store, args: get_stockout_forecast(store, horizon_days=args.horizon_days),
    ),
    "get_dead_stock_capital": ToolSpec(
        name="get_dead_stock_capital",
        kind="read",
        description="Find slow/zero-velocity inventory and compute capital locked in rupees.",
        args_schema=DeadStockArgs,
        fn=lambda store, args: get_dead_stock_capital(store, inactive_days=args.inactive_days),
    ),
    "get_udhaar_aging": ToolSpec(
        name="get_udhaar_aging",
        kind="read",
        description="Bucket customer credit balances into 0-7, 8-30, and 30+ day overdue tiers.",
        args_schema=EmptyArgs,
        fn=lambda store, _args: get_udhaar_aging(store),
    ),
    "get_customer_ledger": ToolSpec(
        name="get_customer_ledger",
        kind="read",
        description="Fetch balance, overdue days, and recent entries for a named customer.",
        args_schema=CustomerLedgerArgs,
        fn=lambda store, args: get_customer_ledger(store, customer_query=args.customer_query),
    ),
    "get_ondc_quotes": ToolSpec(
        name="get_ondc_quotes",
        kind="read",
        description="Compare local distributor vs ONDC Direct supplier prices and savings.",
        args_schema=OndcQuotesArgs,
        fn=lambda store, args: get_ondc_quotes(store, skus=args.skus),
    ),
    "get_score_breakdown": ToolSpec(
        name="get_score_breakdown",
        kind="read",
        description="Get current 300-900 Dukaan Score breakdown and factor reason codes.",
        args_schema=EmptyArgs,
        fn=lambda store, _args: get_score_breakdown(store),
    ),
    "simulate_score": ToolSpec(
        name="simulate_score",
        kind="read",
        description="Simulate score improvement from recovery or clearance actions.",
        args_schema=SimulateScoreArgs,
        fn=lambda store, args: simulate_score(store, actions=args.actions),
    ),
    "draft_purchase_order": ToolSpec(
        name="draft_purchase_order",
        kind="draft",
        description="Create a draft purchase order for at-risk SKUs (requires user confirmation).",
        args_schema=DraftPOArgs,
        fn=lambda store, args: draft_purchase_order(store, supplier=args.supplier, skus=args.skus),
    ),
    "draft_whatsapp_reminder": ToolSpec(
        name="draft_whatsapp_reminder",
        kind="draft",
        description="Draft a WhatsApp Udhaar reminder message for a customer (requires user confirmation).",
        args_schema=DraftReminderArgs,
        fn=lambda store, args: draft_whatsapp_reminder(
            store, customer=args.customer, tone=args.tone, language=args.language
        ),
    ),
    "propose_clearance_bundle": ToolSpec(
        name="propose_clearance_bundle",
        kind="draft",
        description="Propose a discount clearance bundle for dead stock (requires user confirmation).",
        args_schema=ClearanceBundleArgs,
        fn=lambda store, args: propose_clearance_bundle(store, discount_pct=args.discount_pct),
    ),
}

ALLOWED_TOOL_NAMES = tuple(TOOL_REGISTRY.keys())
