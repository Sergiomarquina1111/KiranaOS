"""Draft-only agent tools (never mutate store state without HMAC confirmation_token)."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from app.core.tenancy import ShopStore
from app.services.tools.inventory import get_dead_stock_capital, get_ondc_quotes, get_stockout_forecast
from app.services.tools.udhaar import get_customer_ledger, get_udhaar_aging


def draft_purchase_order(
    store: ShopStore,
    supplier: str | None = None,
    skus: list[str] | None = None,
) -> dict[str, Any]:
    forecast = get_stockout_forecast(store, horizon_days=7)
    target_skus = skus or [it["sku"] for it in forecast["items"][:6]]
    quotes_data = get_ondc_quotes(store, skus=target_skus)

    lines = []
    total_cost = 0.0
    total_savings = 0.0
    chosen_supplier = supplier or "ONDC Direct"

    forecast_map = {it["sku"]: it for it in forecast["items"]}
    for comp in quotes_data["comparisons"]:
        sku = comp["sku"]
        qty = forecast_map.get(sku, {}).get("suggested_reorder_qty", 10)
        matched_q = next(
            (q for q in comp["quotes"] if supplier and supplier.lower() in q["supplier"].lower()),
            comp["quotes"][0],
        )
        unit_price = float(matched_q["price"])
        line_total = round(unit_price * qty, 2)
        total_cost = round(total_cost + line_total, 2)
        total_savings = round(total_savings + comp["unit_savings"] * qty, 2)
        chosen_supplier = matched_q["supplier"] if not supplier else chosen_supplier
        lines.append({
            "sku": sku,
            "name": comp["name"],
            "qty": qty,
            "unit_price": unit_price,
            "line_total": line_total,
            "supplier": matched_q["supplier"],
        })

    return {
        "is_draft": True,
        "action_type": "create_purchase_order",
        "title": f"Draft PO ({len(lines)} SKUs via {chosen_supplier})",
        "summary": f"{len(lines)} low-stock items totaling Rs {total_cost:.0f} (est. savings Rs {total_savings:.0f})",
        "payload": {
            "supplier": chosen_supplier,
            "lines": lines,
            "total_cost": total_cost,
            "estimated_savings": total_savings,
            "source": "agent",
        },
    }


def draft_whatsapp_reminder(
    store: ShopStore,
    customer: str = "",
    tone: str = "polite",
    language: str = "hinglish",
) -> dict[str, Any]:
    profile = store.get_profile()
    shop_name = profile.get("name", "Sharma General Store")
    upi_vpa = profile.get("upi_vpa", "kiranaos@upi")

    if not customer:
        aging = get_udhaar_aging(store)
        if not aging["top_debtors"]:
            return {"is_draft": True, "skipped": True, "reason": "No outstanding Udhaar balances found"}
        customer = aging["top_debtors"][0]["customer_id"]

    ledger = get_customer_ledger(store, customer)
    if not ledger.get("found"):
        return {"is_draft": True, "skipped": True, "reason": f"Customer '{customer}' not found"}

    bal = float(ledger["balance"])
    days = int(ledger["days_outstanding"])
    cname = ledger["name"]
    phone = (ledger.get("phone") or "").replace(" ", "").replace("+", "")

    if language == "english":
        msg = (
            f"Hello {cname}, friendly reminder from {shop_name}: "
            f"your Udhaar balance is Rs {bal:.0f} ({days} days pending). "
            f"You can pay via UPI at {upi_vpa}. Thank you!"
        )
    elif language == "hindi":
        msg = (
            f"Namaste {cname} ji, {shop_name} se vinamra anurodh: "
            f"aapka Rs {bal:.0f} udhaar ({days} din se) baaki hai. "
            f"Kripaya UPI ({upi_vpa}) par bhej dein. Dhanyavaad!"
        )
    else:
        if tone == "firm":
            msg = (
                f"Namaste {cname} ji, {shop_name} se reminder: aapke khate me Rs {bal:.0f} "
                f"{days} din se overdue hai. Please aaj UPI ({upi_vpa}) par clear kar dein."
            )
        else:
            msg = (
                f"Namaste {cname} ji, {shop_name} se chhota reminder: aapka Rs {bal:.0f} udhaar "
                f"({days} din) pending hai. Aap UPI ({upi_vpa}) se pay kar sakte hain. Shukriya!"
            )

    wa_link = f"https://wa.me/{phone}?text={quote(msg)}" if phone else f"https://wa.me/?text={quote(msg)}"

    return {
        "is_draft": True,
        "action_type": "send_whatsapp_reminder",
        "title": f"WhatsApp reminder to {cname}",
        "summary": f"Send {tone} {language} reminder for Rs {bal:.0f} ({days}d pending)",
        "payload": {
            "customer_id": ledger["customer_id"],
            "customer_name": cname,
            "phone": ledger.get("phone"),
            "balance": bal,
            "days_outstanding": days,
            "tone": tone,
            "language": language,
            "message": msg,
            "wa_link": wa_link,
        },
    }


def propose_clearance_bundle(store: ShopStore, discount_pct: float = 20.0) -> dict[str, Any]:
    dead = get_dead_stock_capital(store, inactive_days=21)
    selected = dead["items"][:4]
    items_out = []
    recoverable = 0.0
    for d in selected:
        new_price = round(d["unit_price"] * (1.0 - discount_pct / 100.0), 2)
        recoverable = round(recoverable + new_price * d["stock"], 2)
        items_out.append({
            "sku": d["sku"],
            "name": d["name"],
            "stock": d["stock"],
            "old_price": d["unit_price"],
            "new_price": new_price,
            "capital_locked": d["capital_locked"],
        })

    return {
        "is_draft": True,
        "action_type": "apply_clearance_bundle",
        "title": f"Clearance discount ({discount_pct:.0f}% off on {len(items_out)} slow SKUs)",
        "summary": f"Unlock up to Rs {recoverable:.0f} tied in {len(items_out)} dead-stock SKUs",
        "payload": {
            "discount_pct": discount_pct,
            "recoverable_revenue": recoverable,
            "items": items_out,
        },
    }
