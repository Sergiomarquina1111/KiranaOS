from __future__ import annotations

import json
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

from fastapi import Depends, HTTPException
from firebase_admin import firestore
from google.cloud import firestore as gcf

from app.auth import current_user
from app.config import (
    BASE_DIR,
    DEFAULT_CREDIT_LIMIT,
    DEFAULT_UPI_VPA,
    LOCAL_STORE_PATH,
    STORAGE_BACKEND,
)
from app.firebase_client import credentials_available, get_db
from app.models import CheckoutIn, CustomerIn, ProductIn, SettlementIn, ShopProfileIn


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(val: Any) -> Any:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val.isoformat()
    return val


def _parse_dt(val: Any) -> datetime:
    if isinstance(val, datetime):
        return val if val.tzinfo is not None else val.replace(tzinfo=timezone.utc)
    if isinstance(val, str):
        parsed = datetime.fromisoformat(val.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
    return _utc_now()


def _slugify_sku(raw: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in raw.strip())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or uuid.uuid4().hex[:10]


def _build_upi_uri(vpa: str, name: str, amount: float, ref: str) -> str:
    return (
        f"upi://pay?pa={quote(vpa)}&pn={quote(name)}"
        f"&am={amount:.2f}&cu=INR&tn={quote(f'KiranaOS {ref}')}"
    )


class ShopStore(Protocol):
    uid: str

    def get_profile(self) -> dict[str, Any]: ...
    def update_profile(self, payload: ShopProfileIn) -> dict[str, Any]: ...
    def list_products(self) -> list[dict[str, Any]]: ...
    def get_product(self, sku_or_barcode: str) -> dict[str, Any] | None: ...
    def upsert_product(self, payload: ProductIn) -> dict[str, Any]: ...
    def checkout(self, payload: CheckoutIn, ts: datetime | None = None) -> dict[str, Any]: ...
    def list_sales(self, limit: int = 50, since: datetime | None = None) -> list[dict[str, Any]]: ...
    def list_customers(self) -> list[dict[str, Any]]: ...
    def create_customer(self, payload: CustomerIn, ts: datetime | None = None) -> dict[str, Any]: ...
    def get_customer(self, customer_id: str) -> dict[str, Any] | None: ...
    def settle_customer(
        self, customer_id: str, payload: SettlementIn, ts: datetime | None = None
    ) -> dict[str, Any]: ...
    def reset_shop(self) -> None: ...
    def bulk_seed(
        self,
        profile: dict[str, Any],
        products: list[dict[str, Any]],
        customers: list[dict[str, Any]],
        sales: list[dict[str, Any]],
        entries_by_customer: dict[str, list[dict[str, Any]]],
    ) -> None: ...
    def save_agent_run(self, run_doc: dict[str, Any], action_cards: list[dict[str, Any]]) -> dict[str, Any]: ...
    def get_agent_run(self, run_id: str) -> dict[str, Any] | None: ...
    def list_agent_runs(self, limit: int = 20) -> list[dict[str, Any]]: ...
    def get_agent_action(self, action_id: str) -> dict[str, Any] | None: ...
    def execute_agent_action(self, action_id: str, nonce: str) -> dict[str, Any]: ...
    def list_purchase_orders(self, limit: int = 20) -> list[dict[str, Any]]: ...


class MemoryDatabase:
    """Thread-safe shop-partitioned store for tests and offline/local dev."""

    def __init__(self, persist_path: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._persist_path = persist_path
        self._shops: dict[str, dict[str, Any]] = {}
        if persist_path and persist_path.exists():
            self._load()

    def _load(self) -> None:
        if not self._persist_path or not self._persist_path.exists():
            return
        try:
            raw = json.loads(self._persist_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._shops = raw
        except Exception:
            self._shops = {}

    def _save(self) -> None:
        if not self._persist_path:
            return
        self._persist_path.parent.mkdir(parents=True, exist_ok=True)
        self._persist_path.write_text(
            json.dumps(self._shops, default=_to_iso, indent=2),
            encoding="utf-8",
        )

    def clear(self) -> None:
        with self._lock:
            self._shops.clear()
            if self._persist_path and self._persist_path.exists():
                self._persist_path.unlink()

    def ensure_shop(self, uid: str) -> dict[str, Any]:
        with self._lock:
            if uid not in self._shops:
                self._shops[uid] = {
                    "profile": {
                        "uid": uid,
                        "name": "Sharma General Store",
                        "upi_vpa": DEFAULT_UPI_VPA,
                        "credit_limit_default": DEFAULT_CREDIT_LIMIT,
                    },
                    "products": {},
                    "sales": {},
                    "udhaar": {},
                    "entries": {},
                    "purchase_orders": {},
                    "agent_runs": {},
                    "agent_actions": {},
                    "used_nonces": {},
                    "idempotency": {},
                }
            return self._shops[uid]


class InMemoryShopStore:
    def __init__(self, db: MemoryDatabase, uid: str) -> None:
        self.db = db
        self.uid = uid

    def _shop(self) -> dict[str, Any]:
        return self.db.ensure_shop(self.uid)

    def get_profile(self) -> dict[str, Any]:
        with self.db._lock:
            return deepcopy(self._shop()["profile"])

    def update_profile(self, payload: ShopProfileIn) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            shop["profile"] = {
                "uid": self.uid,
                "name": payload.name,
                "upi_vpa": payload.upi_vpa,
                "credit_limit_default": payload.credit_limit_default,
            }
            self.db._save()
            return deepcopy(shop["profile"])

    def list_products(self) -> list[dict[str, Any]]:
        with self.db._lock:
            products = list(self._shop()["products"].values())
            return [deepcopy(p) for p in products]

    def _resolve_sku(self, sku_or_barcode: str) -> str | None:
        products = self._shop()["products"]
        if sku_or_barcode in products:
            return sku_or_barcode
        for sku, doc in products.items():
            if doc.get("barcode") == sku_or_barcode:
                return sku
        return None

    def get_product(self, sku_or_barcode: str) -> dict[str, Any] | None:
        with self.db._lock:
            sku = self._resolve_sku(sku_or_barcode)
            if sku is None:
                return None
            return deepcopy(self._shop()["products"][sku])

    def upsert_product(self, payload: ProductIn) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            sku = payload.sku.strip() if payload.sku else payload.barcode.strip()
            now = _to_iso(_utc_now())
            doc = {
                "id": sku,
                "sku": sku,
                "barcode": payload.barcode.strip(),
                "name": payload.name.strip(),
                "aliases": list(payload.aliases),
                "price": round(float(payload.price), 2),
                "cost": round(float(payload.cost), 2),
                "stock": int(payload.stock),
                "reorder_level": int(payload.reorder_level),
                "category": payload.category.strip(),
                "unit": payload.unit.strip(),
                "supplier_quotes": [q.model_dump() for q in payload.supplier_quotes],
                "updated_at": now,
            }
            existing = shop["products"].get(sku, {})
            merged = {**existing, **doc}
            shop["products"][sku] = merged
            self.db._save()
            return deepcopy(merged)

    def checkout(self, payload: CheckoutIn, ts: datetime | None = None) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            idem_key = payload.idempotency_key or uuid.uuid4().hex
            if idem_key in shop["idempotency"]:
                return deepcopy(shop["idempotency"][idem_key]["response"])

            now = _to_iso(ts or _utc_now())
            merged_qty: dict[str, int] = {}
            for item in payload.items:
                resolved = self._resolve_sku(item.sku)
                if resolved is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Product '{item.sku}' not found. Add it in Inventory first.",
                    )
                merged_qty[resolved] = merged_qty.get(resolved, 0) + item.qty

            line_items: list[dict[str, Any]] = []
            stock_updates: dict[str, int] = {}
            total = 0.0

            for sku, qty in merged_qty.items():
                product = shop["products"][sku]
                available = int(product.get("stock", 0))
                if available < qty:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Only {available} left in stock for {product['name']}",
                    )
                unit_price = float(product["price"])
                unit_cost = float(product.get("cost", 0))
                line_total = round(unit_price * qty, 2)
                total = round(total + line_total, 2)
                stock_updates[sku] = available - qty
                line_items.append(
                    {
                        "sku": sku,
                        "barcode": product.get("barcode", sku),
                        "name": product["name"],
                        "qty": qty,
                        "price": unit_price,
                        "cost": unit_cost,
                        "line_total": line_total,
                    }
                )

            customer = None
            new_balance = None
            if payload.payment.mode == "udhaar":
                if not payload.customer_id:
                    raise HTTPException(status_code=400, detail="Choose a customer for udhaar sales")
                customer = shop["udhaar"].get(payload.customer_id)
                if customer is None:
                    raise HTTPException(status_code=404, detail="Customer not found")
                profile = shop["profile"]
                credit_limit = float(customer.get("credit_limit") or profile["credit_limit_default"])
                current_balance = float(customer.get("balance", 0))
                new_balance = round(current_balance + total, 2)
                if new_balance > credit_limit:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Credit limit exceeded for {customer['name']}: "
                            f"balance {current_balance:.0f} + {total:.0f} > limit {credit_limit:.0f}"
                        ),
                    )

            # Commit mutations atomically
            for sku, new_stock in stock_updates.items():
                shop["products"][sku]["stock"] = new_stock
                shop["products"][sku]["updated_at"] = now

            sale_id = uuid.uuid4().hex[:16]
            sale_doc = {
                "id": sale_id,
                "items": line_items,
                "total": total,
                "payment": payload.payment.model_dump(),
                "customer_id": payload.customer_id,
                "idempotency_key": idem_key,
                "ts": now,
            }
            shop["sales"][sale_id] = sale_doc

            if customer is not None and new_balance is not None:
                customer["balance"] = new_balance
                customer["updated_at"] = now
                customer["last_entry_ts"] = now
                entry_id = uuid.uuid4().hex[:16]
                summary_note = payload.note or ", ".join(
                    f"{i['qty']}x {i['name']}" for i in line_items[:3]
                )
                shop["entries"].setdefault(customer["id"], []).append(
                    {
                        "id": entry_id,
                        "type": "credit",
                        "amount": total,
                        "ref_sale_id": sale_id,
                        "note": summary_note,
                        "ts": now,
                    }
                )

            profile = shop["profile"]
            upi_uri = (
                _build_upi_uri(profile["upi_vpa"], profile["name"], total, sale_id)
                if payload.payment.mode == "upi"
                else None
            )

            response = {
                "sale_id": sale_id,
                "items": line_items,
                "total": total,
                "payment": payload.payment.model_dump(),
                "customer_id": payload.customer_id,
                "customer_balance": new_balance,
                "idempotency_key": idem_key,
                "upi_uri": upi_uri,
                "ts": now,
            }
            shop["idempotency"][idem_key] = {"sale_id": sale_id, "response": deepcopy(response), "ts": now}
            self.db._save()
            return response

    def list_sales(self, limit: int = 50, since: datetime | None = None) -> list[dict[str, Any]]:
        with self.db._lock:
            sales = list(self._shop()["sales"].values())
            if since is not None:
                since_dt = _parse_dt(since)
                sales = [s for s in sales if _parse_dt(s["ts"]) >= since_dt]
            sales.sort(key=lambda s: _parse_dt(s["ts"]), reverse=True)
            return [deepcopy(s) for s in sales[:limit]]

    def list_customers(self) -> list[dict[str, Any]]:
        with self.db._lock:
            shop = self._shop()
            now = _utc_now()
            out = []
            for cust in shop["udhaar"].values():
                c = deepcopy(cust)
                last_ts = c.get("last_entry_ts") or c.get("created_at")
                days = max(0, (now - _parse_dt(last_ts)).days) if last_ts else 0
                c["days_outstanding"] = days if float(c.get("balance", 0)) > 0 else 0
                c["is_overdue"] = c["days_outstanding"] > 30 and float(c.get("balance", 0)) > 0
                out.append(c)
            out.sort(key=lambda c: (float(c.get("balance", 0)), c["days_outstanding"]), reverse=True)
            return out

    def create_customer(self, payload: CustomerIn, ts: datetime | None = None) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            now = _to_iso(ts or _utc_now())
            cid = _slugify_sku(payload.name)
            if cid in shop["udhaar"]:
                cid = f"{cid}-{uuid.uuid4().hex[:6]}"
            limit = payload.credit_limit or float(shop["profile"]["credit_limit_default"])
            doc = {
                "id": cid,
                "name": payload.name.strip(),
                "aliases": list(payload.aliases),
                "phone": payload.phone,
                "credit_limit": round(float(limit), 2),
                "balance": 0.0,
                "created_at": now,
                "updated_at": now,
                "last_entry_ts": now,
            }
            shop["udhaar"][cid] = doc
            shop["entries"].setdefault(cid, [])
            self.db._save()
            return deepcopy(doc)

    def get_customer(self, customer_id: str) -> dict[str, Any] | None:
        with self.db._lock:
            shop = self._shop()
            cust = shop["udhaar"].get(customer_id)
            if cust is None:
                return None
            c = deepcopy(cust)
            entries = deepcopy(shop["entries"].get(customer_id, []))
            entries.sort(key=lambda e: _parse_dt(e["ts"]), reverse=True)
            c["entries"] = entries
            last_ts = c.get("last_entry_ts") or c.get("created_at")
            days = max(0, (_utc_now() - _parse_dt(last_ts)).days) if last_ts else 0
            c["days_outstanding"] = days if float(c.get("balance", 0)) > 0 else 0
            c["is_overdue"] = c["days_outstanding"] > 30 and float(c.get("balance", 0)) > 0
            return c

    def settle_customer(
        self, customer_id: str, payload: SettlementIn, ts: datetime | None = None
    ) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            idem_key = f"settle:{customer_id}:{payload.idempotency_key}" if payload.idempotency_key else None
            if idem_key and idem_key in shop["idempotency"]:
                return deepcopy(shop["idempotency"][idem_key]["response"])

            cust = shop["udhaar"].get(customer_id)
            if cust is None:
                raise HTTPException(status_code=404, detail="Customer not found")

            current_balance = round(float(cust.get("balance", 0)), 2)
            if current_balance <= 0:
                raise HTTPException(status_code=409, detail="Customer has no outstanding balance")
            if payload.amount > current_balance:
                raise HTTPException(
                    status_code=409,
                    detail=f"Settlement {payload.amount:.2f} exceeds balance {current_balance:.2f}",
                )

            now = _to_iso(ts or _utc_now())
            new_balance = round(current_balance - float(payload.amount), 2)
            cust["balance"] = new_balance
            cust["updated_at"] = now
            cust["last_entry_ts"] = now

            entry = {
                "id": uuid.uuid4().hex[:16],
                "type": "settlement",
                "amount": round(float(payload.amount), 2),
                "ref_sale_id": None,
                "note": payload.note or "Payment received",
                "ts": now,
            }
            shop["entries"].setdefault(customer_id, []).append(entry)
            response = {
                "customer_id": customer_id,
                "settled_amount": entry["amount"],
                "new_balance": new_balance,
                "entry": entry,
            }
            if idem_key:
                shop["idempotency"][idem_key] = {"response": deepcopy(response), "ts": now}
            self.db._save()
            return response

    def reset_shop(self) -> None:
        with self.db._lock:
            if self.uid in self.db._shops:
                del self.db._shops[self.uid]
                self.db._save()

    def bulk_seed(
        self,
        profile: dict[str, Any],
        products: list[dict[str, Any]],
        customers: list[dict[str, Any]],
        sales: list[dict[str, Any]],
        entries_by_customer: dict[str, list[dict[str, Any]]],
    ) -> None:
        with self.db._lock:
            shop = self._shop()
            shop["profile"] = deepcopy(profile)
            shop["products"] = {p["sku"]: deepcopy(p) for p in products}
            shop["udhaar"] = {c["id"]: deepcopy(c) for c in customers}
            shop["sales"] = {s["id"]: deepcopy(s) for s in sales}
            shop["entries"] = {cid: deepcopy(entries) for cid, entries in entries_by_customer.items()}
            shop["idempotency"] = {}
            self.db._save()

    def save_agent_run(self, run_doc: dict[str, Any], action_cards: list[dict[str, Any]]) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            run_id = run_doc["id"]
            shop["agent_runs"][run_id] = deepcopy(run_doc)
            for card in action_cards:
                shop["agent_actions"][card["action_id"]] = deepcopy(card)
            self.db._save()
            return deepcopy(run_doc)

    def get_agent_run(self, run_id: str) -> dict[str, Any] | None:
        with self.db._lock:
            run = self._shop()["agent_runs"].get(run_id)
            return deepcopy(run) if run else None

    def list_agent_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.db._lock:
            runs = list(self._shop()["agent_runs"].values())
            runs.sort(key=lambda r: _parse_dt(r["ts"]), reverse=True)
            return [deepcopy(r) for r in runs[:limit]]

    def get_agent_action(self, action_id: str) -> dict[str, Any] | None:
        with self.db._lock:
            act = self._shop()["agent_actions"].get(action_id)
            return deepcopy(act) if act else None

    def execute_agent_action(self, action_id: str, nonce: str) -> dict[str, Any]:
        with self.db._lock:
            shop = self._shop()
            act = shop["agent_actions"].get(action_id)
            if act is None:
                raise HTTPException(status_code=404, detail="Action not found")
            if act.get("status") != "draft" or nonce in shop["used_nonces"]:
                raise HTTPException(status_code=409, detail="Confirmation token already used")

            now = _to_iso(_utc_now())
            shop["used_nonces"][nonce] = {"action_id": action_id, "ts": now}
            act["status"] = "confirmed"
            act["confirmed_at"] = now

            action_type = act["action_type"]
            payload = act["payload"]
            exec_result: dict[str, Any] = {}

            if action_type == "create_purchase_order":
                po_id = f"po-{uuid.uuid4().hex[:10]}"
                po_doc = {
                    "id": po_id,
                    "lines": deepcopy(payload.get("lines", [])),
                    "supplier": payload.get("supplier", "ONDC Direct"),
                    "total_cost": float(payload.get("total_cost", 0)),
                    "status": "confirmed",
                    "source": "agent",
                    "ts": now,
                }
                shop["purchase_orders"][po_id] = po_doc
                exec_result = {"purchase_order": po_doc}
            elif action_type == "send_whatsapp_reminder":
                exec_result = {
                    "customer_id": payload.get("customer_id"),
                    "wa_link": payload.get("wa_link"),
                    "message": payload.get("message"),
                    "dispatched": True,
                }
            elif action_type == "apply_clearance_bundle":
                updated_skus = []
                discount_pct = float(payload.get("discount_pct", 15.0))
                for item in payload.get("items", []):
                    sku = item["sku"]
                    if sku in shop["products"]:
                        prod = shop["products"][sku]
                        orig_price = float(prod.get("original_price", prod["price"]))
                        new_price = round(orig_price * (1.0 - discount_pct / 100.0), 2)
                        prod["original_price"] = orig_price
                        prod["price"] = new_price
                        prod["clearance_discount_pct"] = discount_pct
                        prod["updated_at"] = now
                        updated_skus.append({"sku": sku, "new_price": new_price})
                exec_result = {"updated_skus": updated_skus, "discount_pct": discount_pct}

            # Sync updated status inside stored run card if present
            run_id = act.get("run_id")
            if run_id and run_id in shop["agent_runs"]:
                for card in shop["agent_runs"][run_id].get("action_cards", []):
                    if card.get("action_id") == action_id:
                        card["status"] = "confirmed"
                        card["confirmed_at"] = now

            self.db._save()
            return {
                "action_id": action_id,
                "action_type": action_type,
                "status": "confirmed",
                "confirmed_at": now,
                "result": exec_result,
            }

    def list_purchase_orders(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.db._lock:
            orders = list(self._shop()["purchase_orders"].values())
            orders.sort(key=lambda o: _parse_dt(o["ts"]), reverse=True)
            return [deepcopy(o) for o in orders[:limit]]


class FirestoreShopStore:
    """Strictly shop-scoped Firestore repository under shops/{uid}/..."""

    def __init__(self, db: Any, uid: str) -> None:
        self.db = db
        self.uid = uid
        self._shop_ref = db.collection("shops").document(uid)

    def _col(self, name: str):
        return self._shop_ref.collection(name)

    def get_profile(self) -> dict[str, Any]:
        snap = self._shop_ref.get()
        if snap.exists:
            data = snap.to_dict() or {}
            return {
                "uid": self.uid,
                "name": data.get("name", "Sharma General Store"),
                "upi_vpa": data.get("upi_vpa", DEFAULT_UPI_VPA),
                "credit_limit_default": float(data.get("credit_limit_default", DEFAULT_CREDIT_LIMIT)),
            }
        return {
            "uid": self.uid,
            "name": "Sharma General Store",
            "upi_vpa": DEFAULT_UPI_VPA,
            "credit_limit_default": DEFAULT_CREDIT_LIMIT,
        }

    def update_profile(self, payload: ShopProfileIn) -> dict[str, Any]:
        data = {
            "uid": self.uid,
            "name": payload.name,
            "upi_vpa": payload.upi_vpa,
            "credit_limit_default": payload.credit_limit_default,
            "updated_at": _utc_now(),
        }
        self._shop_ref.set(data, merge=True)
        return self.get_profile()

    def list_products(self) -> list[dict[str, Any]]:
        return [{"id": d.id, "sku": d.id, **d.to_dict()} for d in self._col("products").stream()]

    def _resolve_sku(self, sku_or_barcode: str) -> str | None:
        direct = self._col("products").document(sku_or_barcode).get()
        if direct.exists:
            return direct.id
        matches = list(
            self._col("products")
            .where(filter=gcf.FieldFilter("barcode", "==", sku_or_barcode))
            .limit(1)
            .stream()
        )
        return matches[0].id if matches else None

    def get_product(self, sku_or_barcode: str) -> dict[str, Any] | None:
        sku = self._resolve_sku(sku_or_barcode)
        if sku is None:
            return None
        snap = self._col("products").document(sku).get()
        if not snap.exists:
            return None
        return {"id": snap.id, "sku": snap.id, **snap.to_dict()}

    def upsert_product(self, payload: ProductIn) -> dict[str, Any]:
        sku = payload.sku.strip() if payload.sku else payload.barcode.strip()
        now = _utc_now()
        data = {
            "sku": sku,
            "barcode": payload.barcode.strip(),
            "name": payload.name.strip(),
            "aliases": list(payload.aliases),
            "price": round(float(payload.price), 2),
            "cost": round(float(payload.cost), 2),
            "stock": int(payload.stock),
            "reorder_level": int(payload.reorder_level),
            "category": payload.category.strip(),
            "unit": payload.unit.strip(),
            "supplier_quotes": [q.model_dump() for q in payload.supplier_quotes],
            "updated_at": now,
        }
        self._col("products").document(sku).set(data, merge=True)
        return {"id": sku, **data}

    def checkout(self, payload: CheckoutIn, ts: datetime | None = None) -> dict[str, Any]:
        idem_key = payload.idempotency_key or uuid.uuid4().hex
        resolved_qty: dict[str, int] = {}
        for item in payload.items:
            sku = self._resolve_sku(item.sku)
            if sku is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product '{item.sku}' not found. Add it in Inventory first.",
                )
            resolved_qty[sku] = resolved_qty.get(sku, 0) + item.qty

        @firestore.transactional
        def _txn(transaction):
            idem_ref = self._col("idempotency").document(idem_key)
            idem_snap = idem_ref.get(transaction=transaction)
            if idem_snap.exists:
                return idem_snap.to_dict()["response"]

            shop_snap = self._shop_ref.get(transaction=transaction)
            shop_data = shop_snap.to_dict() if shop_snap.exists else {}
            profile = {
                "name": shop_data.get("name", "Sharma General Store"),
                "upi_vpa": shop_data.get("upi_vpa", DEFAULT_UPI_VPA),
                "credit_limit_default": float(
                    shop_data.get("credit_limit_default", DEFAULT_CREDIT_LIMIT)
                ),
            }

            product_snaps: dict[str, tuple[Any, dict[str, Any]]] = {}
            for sku in resolved_qty:
                p_ref = self._col("products").document(sku)
                p_snap = p_ref.get(transaction=transaction)
                if not p_snap.exists:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Product '{sku}' not found. Add it in Inventory first.",
                    )
                product_snaps[sku] = (p_ref, p_snap.to_dict())

            customer_ref = None
            customer_data = None
            if payload.payment.mode == "udhaar":
                if not payload.customer_id:
                    raise HTTPException(status_code=400, detail="Choose a customer for udhaar sales")
                customer_ref = self._col("udhaar").document(payload.customer_id)
                c_snap = customer_ref.get(transaction=transaction)
                if not c_snap.exists:
                    raise HTTPException(status_code=404, detail="Customer not found")
                customer_data = c_snap.to_dict()

            # Validate stock and totals after all reads
            total = 0.0
            line_items: list[dict[str, Any]] = []
            stock_updates: list[tuple[Any, int]] = []
            for sku, qty in resolved_qty.items():
                p_ref, p = product_snaps[sku]
                available = int(p.get("stock", 0))
                if available < qty:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Only {available} left in stock for {p['name']}",
                    )
                unit_price = float(p["price"])
                unit_cost = float(p.get("cost", 0))
                line_total = round(unit_price * qty, 2)
                total = round(total + line_total, 2)
                stock_updates.append((p_ref, available - qty))
                line_items.append(
                    {
                        "sku": sku,
                        "barcode": p.get("barcode", sku),
                        "name": p["name"],
                        "qty": qty,
                        "price": unit_price,
                        "cost": unit_cost,
                        "line_total": line_total,
                    }
                )

            new_balance = None
            if customer_ref is not None and customer_data is not None:
                credit_limit = float(
                    customer_data.get("credit_limit") or profile["credit_limit_default"]
                )
                current_balance = float(customer_data.get("balance", 0))
                new_balance = round(current_balance + total, 2)
                if new_balance > credit_limit:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Credit limit exceeded for {customer_data['name']}: "
                            f"balance {current_balance:.0f} + {total:.0f} > limit {credit_limit:.0f}"
                        ),
                    )

            now = ts or _utc_now()
            for p_ref, new_stock in stock_updates:
                transaction.update(p_ref, {"stock": new_stock, "updated_at": now})

            sale_ref = self._col("sales").document()
            sale_doc = {
                "items": line_items,
                "total": total,
                "payment": payload.payment.model_dump(),
                "customer_id": payload.customer_id,
                "idempotency_key": idem_key,
                "ts": now,
            }
            transaction.set(sale_ref, sale_doc)

            if customer_ref is not None and new_balance is not None:
                transaction.update(
                    customer_ref,
                    {"balance": new_balance, "updated_at": now, "last_entry_ts": now},
                )
                entry_ref = customer_ref.collection("entries").document()
                summary_note = payload.note or ", ".join(
                    f"{i['qty']}x {i['name']}" for i in line_items[:3]
                )
                transaction.set(
                    entry_ref,
                    {
                        "type": "credit",
                        "amount": total,
                        "ref_sale_id": sale_ref.id,
                        "note": summary_note,
                        "ts": now,
                    },
                )

            upi_uri = (
                _build_upi_uri(profile["upi_vpa"], profile["name"], total, sale_ref.id)
                if payload.payment.mode == "upi"
                else None
            )
            response = {
                "sale_id": sale_ref.id,
                "items": line_items,
                "total": total,
                "payment": payload.payment.model_dump(),
                "customer_id": payload.customer_id,
                "customer_balance": new_balance,
                "idempotency_key": idem_key,
                "upi_uri": upi_uri,
                "ts": _to_iso(now),
            }
            transaction.set(idem_ref, {"sale_id": sale_ref.id, "response": response, "ts": now})
            return response

        return _txn(self.db.transaction())

    def list_sales(self, limit: int = 50, since: datetime | None = None) -> list[dict[str, Any]]:
        query = self._col("sales")
        if since is not None:
            query = query.where(filter=gcf.FieldFilter("ts", ">=", _parse_dt(since)))
        query = query.order_by("ts", direction=gcf.Query.DESCENDING).limit(limit)
        return [{"id": d.id, **d.to_dict()} for d in query.stream()]

    def list_customers(self) -> list[dict[str, Any]]:
        now = _utc_now()
        out = []
        for d in self._col("udhaar").stream():
            c = {"id": d.id, **d.to_dict()}
            last_ts = c.get("last_entry_ts") or c.get("created_at")
            days = max(0, (now - _parse_dt(last_ts)).days) if last_ts else 0
            c["days_outstanding"] = days if float(c.get("balance", 0)) > 0 else 0
            c["is_overdue"] = c["days_outstanding"] > 30 and float(c.get("balance", 0)) > 0
            out.append(c)
        out.sort(key=lambda c: (float(c.get("balance", 0)), c["days_outstanding"]), reverse=True)
        return out

    def create_customer(self, payload: CustomerIn, ts: datetime | None = None) -> dict[str, Any]:
        profile = self.get_profile()
        now = ts or _utc_now()
        limit = payload.credit_limit or float(profile["credit_limit_default"])
        ref = self._col("udhaar").document()
        data = {
            "name": payload.name.strip(),
            "aliases": list(payload.aliases),
            "phone": payload.phone,
            "credit_limit": round(float(limit), 2),
            "balance": 0.0,
            "created_at": now,
            "updated_at": now,
            "last_entry_ts": now,
        }
        ref.set(data)
        return {"id": ref.id, **data}

    def get_customer(self, customer_id: str) -> dict[str, Any] | None:
        ref = self._col("udhaar").document(customer_id)
        snap = ref.get()
        if not snap.exists:
            return None
        c = {"id": snap.id, **snap.to_dict()}
        entries = [
            {"id": e.id, **e.to_dict()}
            for e in ref.collection("entries")
            .order_by("ts", direction=gcf.Query.DESCENDING)
            .stream()
        ]
        c["entries"] = entries
        last_ts = c.get("last_entry_ts") or c.get("created_at")
        days = max(0, (_utc_now() - _parse_dt(last_ts)).days) if last_ts else 0
        c["days_outstanding"] = days if float(c.get("balance", 0)) > 0 else 0
        c["is_overdue"] = c["days_outstanding"] > 30 and float(c.get("balance", 0)) > 0
        return c

    def settle_customer(
        self, customer_id: str, payload: SettlementIn, ts: datetime | None = None
    ) -> dict[str, Any]:
        idem_key = f"settle:{customer_id}:{payload.idempotency_key}" if payload.idempotency_key else None

        @firestore.transactional
        def _txn(transaction):
            idem_ref = self._col("idempotency").document(idem_key) if idem_key else None
            if idem_ref is not None:
                idem_snap = idem_ref.get(transaction=transaction)
                if idem_snap.exists:
                    return idem_snap.to_dict()["response"]

            cust_ref = self._col("udhaar").document(customer_id)
            cust_snap = cust_ref.get(transaction=transaction)
            if not cust_snap.exists:
                raise HTTPException(status_code=404, detail="Customer not found")

            cust = cust_snap.to_dict()
            current_balance = round(float(cust.get("balance", 0)), 2)
            if current_balance <= 0:
                raise HTTPException(status_code=409, detail="Customer has no outstanding balance")
            if payload.amount > current_balance:
                raise HTTPException(
                    status_code=409,
                    detail=f"Settlement {payload.amount:.2f} exceeds balance {current_balance:.2f}",
                )

            now = ts or _utc_now()
            new_balance = round(current_balance - float(payload.amount), 2)
            transaction.update(
                cust_ref,
                {"balance": new_balance, "updated_at": now, "last_entry_ts": now},
            )
            entry_ref = cust_ref.collection("entries").document()
            entry_data = {
                "type": "settlement",
                "amount": round(float(payload.amount), 2),
                "ref_sale_id": None,
                "note": payload.note or "Payment received",
                "ts": now,
            }
            transaction.set(entry_ref, entry_data)
            response = {
                "customer_id": customer_id,
                "settled_amount": entry_data["amount"],
                "new_balance": new_balance,
                "entry": {"id": entry_ref.id, **entry_data, "ts": _to_iso(now)},
            }
            if idem_ref is not None:
                transaction.set(idem_ref, {"response": response, "ts": now})
            return response

        return _txn(self.db.transaction())

    def reset_shop(self) -> None:
        for name in ("products", "sales", "purchase_orders", "agent_runs", "idempotency"):
            for doc in self._col(name).stream():
                doc.reference.delete()
        for cust in self._col("udhaar").stream():
            for entry in cust.reference.collection("entries").stream():
                entry.reference.delete()
            cust.reference.delete()

    def bulk_seed(
        self,
        profile: dict[str, Any],
        products: list[dict[str, Any]],
        customers: list[dict[str, Any]],
        sales: list[dict[str, Any]],
        entries_by_customer: dict[str, list[dict[str, Any]]],
    ) -> None:
        self._shop_ref.set(profile, merge=True)
        batch = self.db.batch()
        ops = 0

        def _commit_if_needed():
            nonlocal batch, ops
            if ops >= 400:
                batch.commit()
                batch = self.db.batch()
                ops = 0

        for p in products:
            ref = self._col("products").document(p["sku"])
            batch.set(ref, {**p, "updated_at": _parse_dt(p.get("updated_at"))})
            ops += 1
            _commit_if_needed()

        for c in customers:
            ref = self._col("udhaar").document(c["id"])
            batch.set(
                ref,
                {
                    **c,
                    "created_at": _parse_dt(c["created_at"]),
                    "updated_at": _parse_dt(c["updated_at"]),
                    "last_entry_ts": _parse_dt(c["last_entry_ts"]),
                },
            )
            ops += 1
            _commit_if_needed()
            for entry in entries_by_customer.get(c["id"], []):
                e_ref = ref.collection("entries").document(entry["id"])
                batch.set(e_ref, {**entry, "ts": _parse_dt(entry["ts"])})
                ops += 1
                _commit_if_needed()

        for s in sales:
            ref = self._col("sales").document(s["id"])
            batch.set(ref, {**s, "ts": _parse_dt(s["ts"])})
            ops += 1
            _commit_if_needed()

        if ops > 0:
            batch.commit()

    def save_agent_run(self, run_doc: dict[str, Any], action_cards: list[dict[str, Any]]) -> dict[str, Any]:
        run_id = run_doc["id"]
        self._col("agent_runs").document(run_id).set({**run_doc, "ts": _parse_dt(run_doc["ts"])})
        for card in action_cards:
            self._col("agent_actions").document(card["action_id"]).set(card)
        return run_doc

    def get_agent_run(self, run_id: str) -> dict[str, Any] | None:
        snap = self._col("agent_runs").document(run_id).get()
        if not snap.exists:
            return None
        return {"id": snap.id, **snap.to_dict()}

    def list_agent_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        q = self._col("agent_runs").order_by("ts", direction=gcf.Query.DESCENDING).limit(limit)
        return [{"id": d.id, **d.to_dict()} for d in q.stream()]

    def get_agent_action(self, action_id: str) -> dict[str, Any] | None:
        snap = self._col("agent_actions").document(action_id).get()
        if not snap.exists:
            return None
        return {"action_id": snap.id, **snap.to_dict()}

    def execute_agent_action(self, action_id: str, nonce: str) -> dict[str, Any]:
        @firestore.transactional
        def _txn(transaction):
            act_ref = self._col("agent_actions").document(action_id)
            nonce_ref = self._col("used_nonces").document(nonce)
            act_snap = act_ref.get(transaction=transaction)
            nonce_snap = nonce_ref.get(transaction=transaction)
            if not act_snap.exists:
                raise HTTPException(status_code=404, detail="Action not found")
            act = act_snap.to_dict()
            if act.get("status") != "draft" or nonce_snap.exists:
                raise HTTPException(status_code=409, detail="Confirmation token already used")

            payload = act["payload"]
            action_type = act["action_type"]
            product_snaps: dict[str, tuple[Any, dict[str, Any]]] = {}
            if action_type == "apply_clearance_bundle":
                for item in payload.get("items", []):
                    p_ref = self._col("products").document(item["sku"])
                    p_snap = p_ref.get(transaction=transaction)
                    if p_snap.exists:
                        product_snaps[item["sku"]] = (p_ref, p_snap.to_dict())

            now = _utc_now()
            transaction.set(nonce_ref, {"action_id": action_id, "ts": now})
            transaction.update(act_ref, {"status": "confirmed", "confirmed_at": now})
            exec_result: dict[str, Any] = {}

            if action_type == "create_purchase_order":
                po_ref = self._col("purchase_orders").document()
                po_doc = {
                    "lines": payload.get("lines", []),
                    "supplier": payload.get("supplier", "ONDC Direct"),
                    "total_cost": float(payload.get("total_cost", 0)),
                    "status": "confirmed",
                    "source": "agent",
                    "ts": now,
                }
                transaction.set(po_ref, po_doc)
                exec_result = {"purchase_order": {"id": po_ref.id, **po_doc, "ts": _to_iso(now)}}
            elif action_type == "send_whatsapp_reminder":
                exec_result = {
                    "customer_id": payload.get("customer_id"),
                    "wa_link": payload.get("wa_link"),
                    "message": payload.get("message"),
                    "dispatched": True,
                }
            elif action_type == "apply_clearance_bundle":
                discount_pct = float(payload.get("discount_pct", 15.0))
                updated_skus = []
                for sku, (p_ref, prod) in product_snaps.items():
                    orig_price = float(prod.get("original_price", prod["price"]))
                    new_price = round(orig_price * (1.0 - discount_pct / 100.0), 2)
                    transaction.update(
                        p_ref,
                        {
                            "original_price": orig_price,
                            "price": new_price,
                            "clearance_discount_pct": discount_pct,
                            "updated_at": now,
                        },
                    )
                    updated_skus.append({"sku": sku, "new_price": new_price})
                exec_result = {"updated_skus": updated_skus, "discount_pct": discount_pct}

            return {
                "action_id": action_id,
                "action_type": action_type,
                "status": "confirmed",
                "confirmed_at": _to_iso(now),
                "result": exec_result,
            }

        return _txn(self.db.transaction())

    def list_purchase_orders(self, limit: int = 20) -> list[dict[str, Any]]:
        q = self._col("purchase_orders").order_by("ts", direction=gcf.Query.DESCENDING).limit(limit)
        return [{"id": d.id, **d.to_dict()} for d in q.stream()]


_default_persist = (
    Path(LOCAL_STORE_PATH)
    if LOCAL_STORE_PATH
    else (BASE_DIR / "local_store.json" if STORAGE_BACKEND == "auto" else None)
)
_memory_db = MemoryDatabase(persist_path=_default_persist)


def get_memory_db() -> MemoryDatabase:
    return _memory_db


def create_shop_store(uid: str) -> ShopStore:
    if STORAGE_BACKEND == "firestore":
        return FirestoreShopStore(get_db(), uid)
    if STORAGE_BACKEND == "memory":
        return InMemoryShopStore(_memory_db, uid)
    if credentials_available():
        return FirestoreShopStore(get_db(), uid)
    return InMemoryShopStore(_memory_db, uid)


def get_shop_store(user: dict = Depends(current_user)) -> ShopStore:
    """FastAPI dependency returning a shop-scoped store for the signed-in tenant."""
    return create_shop_store(user["uid"])
