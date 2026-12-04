def plan_reorders(products: list[dict]) -> list[dict]:
    """
    Rule-based stock agent (version 1).
    It looks at every product and proposes what to reorder.
    Later this is the place to add an LLM that can call tools,
    learn sales speed, and draft supplier orders.
    """
    actions = []
    for p in products:
        stock = p.get("stock", 0)
        level = p.get("reorder_level", 5)
        if stock <= level:
            actions.append({
                "barcode": p["id"],
                "name": p.get("name", ""),
                "stock": stock,
                "suggested_order_qty": max(level * 3 - stock, 1),
                "priority": "high" if stock == 0 else "medium",
                "reason": "Stock is at or below the reorder level",
            })
    return sorted(actions, key=lambda a: (a["priority"] != "high", a["stock"]))
