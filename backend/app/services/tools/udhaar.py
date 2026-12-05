"""Shop-scoped Udhaar aging and customer ledger read tools."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from rapidfuzz import fuzz

from app.core.tenancy import ShopStore, _parse_dt


def summarize_aging_from_customers(
    customers: list[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    ref_now = now or datetime.now(timezone.utc)
    buckets: dict[str, dict[str, Any]] = {
        "0_7": {"count": 0, "amount": 0.0, "customers": []},
        "8_30": {"count": 0, "amount": 0.0, "customers": []},
        "30_plus": {"count": 0, "amount": 0.0, "customers": []},
    }
    total_outstanding = 0.0
    accounts: list[dict[str, Any]] = []

    for c in customers:
        bal = round(float(c.get("balance", 0)), 2)
        if bal <= 0:
            continue
        total_outstanding = round(total_outstanding + bal, 2)
        if c.get("last_entry_ts"):
            days = max(0, (ref_now - _parse_dt(c["last_entry_ts"])).days)
        else:
            days = int(c.get("days_outstanding", 0))
        if days <= 7:
            bkey = "0_7"
        elif days <= 30:
            bkey = "8_30"
        else:
            bkey = "30_plus"

        buckets[bkey]["count"] += 1
        buckets[bkey]["amount"] = round(buckets[bkey]["amount"] + bal, 2)
        entry = {
            "customer_id": c["id"],
            "name": c["name"],
            "phone": c.get("phone"),
            "balance": bal,
            "days_outstanding": days,
            "credit_limit": float(c.get("credit_limit", 5000)),
            "bucket": bkey,
        }
        buckets[bkey]["customers"].append(entry)
        accounts.append(entry)

    accounts.sort(key=lambda x: (x["days_outstanding"] > 30, x["balance"]), reverse=True)
    return {
        "total_outstanding": total_outstanding,
        "active_debtors_count": len(accounts),
        "overdue_30_plus_count": buckets["30_plus"]["count"],
        "overdue_30_plus_amount": buckets["30_plus"]["amount"],
        "buckets": {
            "0_7": {"count": buckets["0_7"]["count"], "amount": buckets["0_7"]["amount"]},
            "8_30": {"count": buckets["8_30"]["count"], "amount": buckets["8_30"]["amount"]},
            "30_plus": {"count": buckets["30_plus"]["count"], "amount": buckets["30_plus"]["amount"]},
        },
        "accounts": accounts,
        "top_debtors": accounts[:10],
    }


def get_udhaar_aging(store: ShopStore) -> dict[str, Any]:
    return summarize_aging_from_customers(store.list_customers())


def get_customer_ledger(store: ShopStore, customer_query: str) -> dict[str, Any]:
    customers = store.list_customers()
    q = customer_query.strip().lower()
    matched_id = None

    for c in customers:
        if c["id"].lower() == q or c["name"].lower() == q:
            matched_id = c["id"]
            break

    if matched_id is None and customers:
        best_score = 0.0
        for c in customers:
            names = [c["name"]] + list(c.get("aliases", []))
            for nm in names:
                score = fuzz.token_set_ratio(q, nm.lower())
                if score > best_score:
                    best_score = score
                    matched_id = c["id"]
        if best_score < 55:
            matched_id = None

    if matched_id is None:
        return {"found": False, "customer_query": customer_query}

    detail = store.get_customer(matched_id)
    if detail is None:
        return {"found": False, "customer_query": customer_query}

    return {
        "found": True,
        "customer_id": detail["id"],
        "name": detail["name"],
        "phone": detail.get("phone"),
        "balance": float(detail.get("balance", 0)),
        "credit_limit": float(detail.get("credit_limit", 5000)),
        "days_outstanding": int(detail.get("days_outstanding", 0)),
        "is_overdue": bool(detail.get("is_overdue", False)),
        "recent_entries": detail.get("entries", [])[:10],
    }
