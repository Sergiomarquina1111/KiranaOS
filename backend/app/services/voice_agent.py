"""
Voice command logic for Kirana OS.

Flow:
  1. plan_command(): the local model reads the English sentence and returns a
     structured intent. Our code checks every product, quantity and price
     against Firestore. Stock questions are answered straight away. Sales are
     returned as a preview and are NOT written yet.
  2. confirm_plan(): when the shopkeeper confirms, the sale is written in one
     Firestore transaction (stock down, sale saved).

The model never decides prices, totals or stock. Those always come from the
database and from this code.
"""
import difflib
import re
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import HTTPException
from firebase_admin import firestore

from app.config import UPI_PAYEE_NAME, UPI_VPA
from app.services.llm import chat_json

PLAN_TTL_SECONDS = 300
_pending: dict[str, dict] = {}

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["sale", "stock_query", "none"]},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "product": {"type": "string"},
                    "quantity": {"type": "integer"},
                },
                "required": ["product", "quantity"],
            },
        },
        "stock_product": {"type": "string"},
        "reply": {"type": "string"},
    },
    "required": ["intent", "reply"],
}


def _norm(text: str) -> str:
    """Lower case and remove spaces and punctuation, so 'Parle-G' and 'parle g' match."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _index(products: list[dict]) -> dict[str, dict]:
    index = {}
    for p in products:
        for name in [p["name"], *p.get("aliases", [])]:
            index[_norm(name)] = p
    return index


def _resolve(name: str, index: dict[str, dict]) -> dict | None:
    key = _norm(name)
    if not key:
        return None
    if key in index:
        return index[key]
    close = difflib.get_close_matches(key, list(index.keys()), n=1, cutoff=0.75)
    return index[close[0]] if close else None


def _system_prompt(products: list[dict]) -> str:
    catalog = "\n".join(
        f'- "{p["name"]}" (other names: {", ".join(p.get("aliases", [])) or "none"}), '
        f'price {p["price"]}, stock {p["stock"]}'
        for p in products
    ) or "- (the shop has no products yet)"
    return (
        "You are the voice assistant for a small Indian grocery shop. The shopkeeper speaks English. "
        "Decide what they want:\n"
        "- intent 'sale': they say items were sold. Put each item in 'items' with the product name "
        "copied EXACTLY from the catalog and an integer quantity.\n"
        "- intent 'stock_query': they ask how much of a product is left. Put the product name in 'stock_product'.\n"
        "- intent 'none': anything else, or when the product or quantity is unclear. Ask a short question in 'reply'.\n"
        "Always write a short, friendly 'reply' in English. Never invent prices.\n"
        "Catalog:\n" + catalog
    )


def _prune() -> None:
    now = time.time()
    for key in [k for k, v in _pending.items() if now - v["created"] > PLAN_TTL_SECONDS]:
        _pending.pop(key, None)


def plan_command(text: str, products: list[dict]) -> dict:
    if not text.strip():
        raise HTTPException(status_code=400, detail="Please say something first")

    raw = chat_json(_system_prompt(products), text.strip(), PLAN_SCHEMA)
    intent = raw.get("intent", "none")
    index = _index(products)

    if intent == "stock_query":
        name = raw.get("stock_product", "")
        product = _resolve(name, index) if name else None
        if not product:
            return {"type": "answer", "reply": f"I could not find {name or 'that product'} in your shop.", "plan_id": None}
        return {"type": "answer", "reply": f"{product['name']}: {product['stock']} left in stock.", "plan_id": None}

    if intent == "sale":
        lines, problems, total = [], [], 0
        for item in raw.get("items", []):
            qty = int(item.get("quantity", 0))
            if qty <= 0:
                problems.append(f"I did not get a valid quantity for {item.get('product', 'an item')}")
                continue
            product = _resolve(item.get("product", ""), index)
            if not product:
                problems.append(f"I do not know the product {item.get('product', '')}")
                continue
            if product["stock"] < qty:
                problems.append(f"Only {product['stock']} {product['name']} left")
                continue
            lines.append({
                "product_id": product["id"],
                "name": product["name"],
                "quantity": qty,
                "price": product["price"],
            })
            total += qty * product["price"]

        if problems or not lines:
            reply = ". ".join(problems) or "I did not catch any products. Please say it again."
            return {"type": "clarify", "reply": reply, "plan_id": None}

        _prune()
        plan_id = uuid.uuid4().hex
        _pending[plan_id] = {"created": time.time(), "items": lines, "total": total}
        summary = ", ".join(f"{l['quantity']} {l['name']}" for l in lines)
        return {
            "type": "sale_preview",
            "reply": f"{summary}. Total is {total} rupees. Cash or UPI?",
            "plan_id": plan_id,
            "items": lines,
            "total": total,
        }

    return {
        "type": "clarify",
        "reply": raw.get("reply") or "Sorry, I did not understand. Please say it again.",
        "plan_id": None,
    }


@firestore.transactional
def _commit_sale(transaction, db, items: list[dict], payment: str) -> list[str]:
    """Reads first, then writes. Stock is rechecked here, so a stale preview cannot oversell."""
    refs = [db.collection("products").document(i["product_id"]) for i in items]
    snaps = [r.get(transaction=transaction) for r in refs]

    for item, snap in zip(items, snaps):
        if not snap.exists:
            raise HTTPException(status_code=404, detail=f"{item['name']} is no longer in the shop list")
        stock = snap.get("stock")
        if stock < item["quantity"]:
            raise HTTPException(status_code=409, detail=f"Only {stock} {item['name']} left now")

    now = datetime.now(timezone.utc)
    sale_ids = []
    for item, ref, snap in zip(items, refs, snaps):
        new_stock = snap.get("stock") - item["quantity"]
        transaction.update(ref, {"stock": new_stock, "updated_at": now})
        sale_ref = db.collection("sales").document()
        transaction.set(sale_ref, {
            "barcode": item["product_id"],
            "product_name": item["name"],
            "qty": item["quantity"],
            "unit_price": item["price"],
            "total": round(item["price"] * item["quantity"], 2),
            "payment": payment,
            "customer_id": None,
            "source": "voice",
            "created_at": now,
        })
        sale_ids.append(sale_ref.id)
    return sale_ids


def confirm_plan(plan_id: str, payment: str, db) -> dict:
    plan = _pending.pop(plan_id, None)
    if not plan or time.time() - plan["created"] > PLAN_TTL_SECONDS:
        raise HTTPException(status_code=404, detail="That sale has expired. Please say it again.")

    sale_ids = _commit_sale(db.transaction(), db, plan["items"], payment)
    total = plan["total"]

    upi_uri = None
    if payment == "upi" and UPI_VPA:
        note = f"Kirana sale {sale_ids[0][:6]}"
        upi_uri = (
            f"upi://pay?pa={quote(UPI_VPA)}&pn={quote(UPI_PAYEE_NAME)}"
            f"&am={total:.2f}&cu=INR&tn={quote(note)}"
        )

    if payment == "upi" and not UPI_VPA:
        message = f"Sale saved for {total} rupees. Set UPI_VPA in backend/.env to show a QR code."
    elif payment == "upi":
        message = f"Sale saved. Show the QR code to collect {total} rupees."
    else:
        message = f"Sale saved. Cash {total} rupees."

    return {"sale_ids": sale_ids, "total": total, "message": message, "upi_uri": upi_uri}


def index_products(products: list[dict]) -> dict[str, dict]:
    return _index(products)
