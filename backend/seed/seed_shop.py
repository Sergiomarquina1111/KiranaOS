"""Synthetic Kirana shop generator (60 SKUs, 15 Udhaar customers, N-day sales across 3 profiles).

Note: Data generated here is synthetic (Poisson demand with weekday, payday, and festival
multipliers). Consequently, forecasting accuracy measured against this generator is an
optimistic upper bound relative to noisy real-world kirana POS logs.
"""

from __future__ import annotations

import argparse
import pathlib
import random
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.core.tenancy import ShopStore, create_shop_store  # noqa: E402

ShopProfileType = Literal["healthy", "average", "stressed"]

PROFILE_PARAMS: dict[ShopProfileType, dict[str, Any]] = {
    "healthy": {
        "shop_name": "Sharma General Store (Healthy)",
        "sales_mult": 1.18,
        "stock_mult": 1.35,
        "udhaar_balance_mult": 0.42,
        "max_aging_days": 14,
        "aging_shift": -8,
        "dead_stock_mult": 0.25,
        "payment_weights": [0.40, 0.52, 0.08],
        "skip_day_prob": 0.0,
        "volatility": 0.12,
    },
    "average": {
        "shop_name": "Sharma General Store",
        "sales_mult": 1.0,
        "stock_mult": 1.0,
        "udhaar_balance_mult": 1.0,
        "max_aging_days": 90,
        "aging_shift": 0,
        "dead_stock_mult": 1.0,
        "payment_weights": [0.52, 0.35, 0.13],
        "skip_day_prob": 0.05,
        "volatility": 0.22,
    },
    "stressed": {
        "shop_name": "Sharma General Store (Stressed)",
        "sales_mult": 0.65,
        "stock_mult": 0.60,
        "udhaar_balance_mult": 1.75,
        "max_aging_days": 120,
        "aging_shift": 22,
        "dead_stock_mult": 2.0,
        "payment_weights": [0.72, 0.08, 0.20],
        "skip_day_prob": 0.26,
        "volatility": 0.45,
    },
}

# (sku, barcode, name, category, unit, price, cost, final_stock, reorder_level, daily_rate, aliases)
SKU_CATALOG: list[tuple[str, str, str, str, str, float, float, int, int, float, list[str]]] = [
    ("parle-g-200g", "8901030865278", "Parle-G Biscuits 200g", "Biscuits & Snacks", "pkt", 10, 8.2, 4, 15, 6.5, ["parle g", "parle", "parleg", "glucose biscuit"]),
    ("maggi-70g", "8901491101806", "Maggi Noodles 70g", "Noodles & Instant", "pkt", 14, 11.5, 9, 20, 5.8, ["maggi", "noodles", "maggie"]),
    ("tata-salt-1kg", "8901058000011", "Tata Salt 1kg", "Staples & Atta", "pkt", 28, 22.5, 6, 10, 3.2, ["tata namak", "namak", "salt"]),
    ("surf-excel-500g", "8901725181046", "Surf Excel Quick Wash 500g", "Home Care", "pkt", 65, 53.0, 5, 8, 2.2, ["surf excel", "surf", "detergent"]),
    ("amul-butter-100g", "8901063010010", "Amul Butter 100g", "Dairy & Bread", "pkt", 58, 50.0, 0, 6, 2.5, ["amul butter", "makhan", "butter"]),
    ("amul-milk-500ml", "8901262010016", "Amul Taaza Milk 500ml", "Dairy & Bread", "pkt", 29, 26.0, 14, 18, 8.0, ["amul doodh", "doodh", "milk", "taaza"]),
    ("colgate-100g", "8901314010012", "Colgate Strong Teeth 100g", "Personal Care", "pc", 55, 44.0, 18, 6, 1.4, ["colgate", "toothpaste", "manjan"]),
    ("aashirvaad-atta-5kg", "8901725010019", "Aashirvaad Atta 5kg", "Staples & Atta", "bag", 245, 212.0, 7, 5, 1.5, ["atta", "aata", "gehun atta", "aashirvaad"]),
    ("fortune-oil-1l", "8901396110014", "Fortune Sunflower Oil 1L", "Staples & Atta", "ltr", 148, 130.0, 11, 6, 1.6, ["fortune tel", "tel", "oil", "sunflower oil"]),
    ("tata-tea-250g", "8901058002107", "Tata Tea Gold 250g", "Beverages", "pkt", 155, 132.0, 10, 5, 1.1, ["tata tea", "chai patti", "chai", "tea"]),
    ("red-label-250g", "8901030502104", "Brooke Bond Red Label 250g", "Beverages", "pkt", 140, 118.0, 12, 4, 0.9, ["red label", "chai patti"]),
    ("haldiram-bhujia-200g", "8904063200018", "Haldiram Aloo Bhujia 200g", "Biscuits & Snacks", "pkt", 55, 43.0, 15, 6, 1.8, ["bhujia", "namkeen", "haldiram"]),
    ("kurkure-masala-75g", "8901491103015", "Kurkure Masala Munch 75g", "Biscuits & Snacks", "pkt", 20, 16.0, 22, 10, 3.0, ["kurkure", "snacks"]),
    ("lays-classic-50g", "8901491102018", "Lay's Classic Salted 50g", "Biscuits & Snacks", "pkt", 20, 16.0, 20, 10, 3.1, ["lays", "chips"]),
    ("good-day-100g", "8901063091019", "Britannia Good Day 100g", "Biscuits & Snacks", "pkt", 25, 20.0, 19, 8, 2.3, ["good day", "biscuit"]),
    ("bourbon-120g", "8901063092016", "Britannia Bourbon 120g", "Biscuits & Snacks", "pkt", 35, 28.0, 14, 6, 1.4, ["bourbon", "chocolate biscuit"]),
    ("marie-gold-250g", "8901063093013", "Britannia Marie Gold 250g", "Biscuits & Snacks", "pkt", 38, 31.0, 16, 6, 1.5, ["marie", "marie gold"]),
    ("oreo-120g", "8901233020015", "Cadbury Oreo Vanilla 120g", "Biscuits & Snacks", "pkt", 35, 28.5, 11, 5, 1.2, ["oreo"]),
    ("nescafe-classic-50g", "8901058805012", "Nescafe Classic Coffee 50g", "Beverages", "jar", 175, 148.0, 9, 3, 0.5, ["nescafe", "coffee"]),
    ("dettol-soap-125g", "8901396311015", "Dettol Original Soap 125g", "Personal Care", "pc", 42, 34.0, 21, 8, 1.9, ["dettol", "sabun", "soap"]),
    ("lifebuoy-125g", "8901030711018", "Lifebuoy Total Soap 125g", "Personal Care", "pc", 34, 27.5, 25, 8, 2.0, ["lifebuoy", "sabun"]),
    ("dove-100g", "8901030712015", "Dove Cream Beauty Bar 100g", "Personal Care", "pc", 62, 51.0, 12, 4, 0.8, ["dove soap", "dove"]),
    ("clinic-plus-175ml", "8901030721017", "Clinic Plus Shampoo 175ml", "Personal Care", "btl", 115, 94.0, 8, 4, 0.7, ["clinic plus", "shampoo"]),
    ("vim-bar-200g", "8901030731016", "Vim Dishwash Bar 200g", "Home Care", "pc", 24, 19.0, 24, 10, 2.4, ["vim bar", "vim", "bartan sabun"]),
    ("harpic-500ml", "8901396321014", "Harpic Power Plus 500ml", "Home Care", "btl", 105, 86.0, 9, 4, 0.35, ["harpic"]),
    ("lizol-500ml", "8901396322011", "Lizol Citrus Floor Cleaner 500ml", "Home Care", "btl", 112, 92.0, 7, 4, 0.35, ["lizol", "phenyl"]),
    ("ariel-500g", "8901396331013", "Ariel Matic Powder 500g", "Home Care", "pkt", 125, 104.0, 8, 4, 0.8, ["ariel"]),
    ("rin-bar-250g", "8901030732013", "Rin Detergent Bar 250g", "Home Care", "pc", 22, 17.5, 22, 10, 2.2, ["rin bar", "rin"]),
    ("wheel-500g", "8901030733010", "Active Wheel Powder 500g", "Home Care", "pkt", 36, 29.0, 16, 8, 1.7, ["wheel"]),
    ("dabur-honey-250g", "8901207011011", "Dabur Honey 250g", "Staples & Atta", "jar", 125, 102.0, 8, 3, 0.32, ["honey", "shahad", "dabur honey"]),
    ("kissan-jam-200g", "8901030811015", "Kissan Mixed Fruit Jam 200g", "Dairy & Bread", "jar", 80, 66.0, 9, 3, 0.6, ["jam", "kissan jam"]),
    ("kissan-ketchup-200g", "8901030812012", "Kissan Tomato Ketchup 200g", "Spices & Condiments", "pkt", 65, 53.0, 11, 4, 0.9, ["ketchup", "sauce"]),
    ("maggi-masala-72g", "8901058811013", "Maggi Masala-ae-Magic 72g", "Spices & Condiments", "pkt", 60, 49.0, 14, 5, 1.3, ["masala", "maggi masala"]),
    ("mdh-garam-masala-100g", "8902102111014", "MDH Garam Masala 100g", "Spices & Condiments", "pkt", 92, 74.0, 10, 4, 0.7, ["garam masala", "mdh"]),
    ("everest-haldi-100g", "8901786111015", "Everest Turmeric Powder 100g", "Spices & Condiments", "pkt", 38, 30.0, 15, 5, 1.2, ["haldi", "turmeric"]),
    ("everest-mirchi-100g", "8901786112012", "Everest Tikhalal Chilli 100g", "Spices & Condiments", "pkt", 54, 43.0, 13, 5, 1.0, ["mirchi", "lal mirch", "chilli"]),
    ("toor-dal-1kg", "8906002111018", "Loose Toor Dal 1kg", "Staples & Atta", "kg", 155, 134.0, 6, 8, 2.0, ["toor dal", "arhar dal", "dal"]),
    ("moong-dal-1kg", "8906002112015", "Yellow Moong Dal 1kg", "Staples & Atta", "kg", 132, 114.0, 12, 5, 1.2, ["moong dal"]),
    ("chana-dal-1kg", "8906002113012", "Chana Dal 1kg", "Staples & Atta", "kg", 98, 84.0, 14, 5, 1.1, ["chana dal"]),
    ("basmati-rice-1kg", "8901808011019", "India Gate Basmati Rice 1kg", "Staples & Atta", "kg", 135, 112.0, 10, 5, 1.5, ["basmati", "chawal", "rice"]),
    ("sona-rice-5kg", "8906002114019", "Sona Masoori Rice 5kg", "Staples & Atta", "bag", 320, 278.0, 6, 4, 0.8, ["rice 5kg", "chawal 5kg"]),
    ("sugar-1kg", "8906002115016", "Refined Sugar 1kg", "Staples & Atta", "kg", 48, 42.0, 8, 12, 3.6, ["cheeni", "chini", "shakkar", "sugar"]),
    ("besan-500g", "8901725021015", "Fortune Besan 500g", "Staples & Atta", "pkt", 58, 48.0, 11, 4, 0.9, ["besan"]),
    ("poha-500g", "8901042111017", "MTR Thin Poha 500g", "Staples & Atta", "pkt", 46, 37.0, 14, 5, 1.1, ["poha"]),
    ("suji-500g", "8906002116013", "Bombay Rava Suji 500g", "Staples & Atta", "pkt", 36, 29.0, 15, 5, 0.9, ["suji", "rava"]),
    ("mustard-oil-1l", "8901396112018", "Fortune Kachi Ghani Mustard Oil 1L", "Staples & Atta", "ltr", 165, 144.0, 9, 4, 1.0, ["sarson tel", "mustard oil"]),
    ("amul-ghee-500ml", "8901262020015", "Amul Pure Cow Ghee 500ml", "Dairy & Bread", "jar", 335, 298.0, 5, 3, 0.30, ["ghee", "amul ghee"]),
    ("amul-paneer-200g", "8901262030014", "Amul Malai Paneer 200g", "Dairy & Bread", "pkt", 92, 79.0, 4, 6, 1.7, ["paneer", "amul paneer"]),
    ("modern-bread-400g", "8901719111013", "Modern Sandwich Bread 400g", "Dairy & Bread", "pkt", 45, 38.0, 3, 8, 3.4, ["bread", "pav"]),
    ("farm-eggs-6pc", "8906002117010", "Fresh Farm Eggs 6 Pack", "Dairy & Bread", "tray", 48, 39.0, 10, 6, 2.2, ["anda", "ande", "eggs"]),
    ("coca-cola-750ml", "5449000011015", "Coca-Cola 750ml", "Beverages", "btl", 45, 36.0, 18, 8, 2.4, ["coke", "cola", "cold drink"]),
    ("bisleri-1l", "8906002118017", "Bisleri Mineral Water 1L", "Beverages", "btl", 20, 14.0, 30, 12, 3.8, ["bisleri", "paani", "water"]),
    ("real-mango-1l", "8901207021010", "Real Activ Mango Juice 1L", "Beverages", "pkt", 120, 96.0, 10, 4, 0.32, ["juice", "mango juice"]),
    ("patanjali-dantkanti-100g", "8904109411016", "Patanjali Dant Kanti 100g", "Personal Care", "pc", 60, 48.0, 13, 4, 0.9, ["dant kanti", "patanjali"]),
    ("jeera-100g", "8906002119014", "Whole Cumin Jeera 100g", "Spices & Condiments", "pkt", 68, 52.0, 12, 4, 0.35, ["jeera", "cumin"]),
    ("test-product-v2", "036000291452", "Test Scan Item 1", "Biscuits & Snacks", "pc", 45, 35.0, 20, 5, 0.25, ["test item"]),
    # Dead-stock SKUs (zero/near-zero movement)
    ("imported-truffle-box", "8909001000011", "Imported Chocolate Truffle Box", "Specialty / Slow", "box", 450, 360.0, 14, 2, 0.0, ["chocolate box", "truffle"]),
    ("scented-candle-set", "8909001000028", "Artisanal Scented Candle Set", "Specialty / Slow", "set", 290, 210.0, 18, 2, 0.0, ["candles", "scented candle"]),
    ("organic-quinoa-500g", "8909001000035", "Organic White Quinoa 500g", "Specialty / Slow", "pkt", 340, 275.0, 11, 2, 0.0, ["quinoa"]),
    ("gourmet-matcha-tin", "8909001000042", "Ceremonial Matcha Tin 50g", "Specialty / Slow", "tin", 520, 410.0, 8, 2, 0.0, ["matcha"]),
]

# (id, name, phone, credit_limit, aging_days, target_balance, aliases)
CUSTOMER_PROFILES: list[tuple[str, str, str, float, int, float, list[str]]] = [
    ("sharma-family", "Sharma Family", "+91 9811100210", 5000, 3, 1240, ["sharma ji", "sharma", "sharma family"]),
    ("ravi-kumar", "Ravi Kumar", "+91 9811100044", 5000, 38, 3450, ["ravi", "ravi ji", "ravi kumar"]),
    ("patil-nivas", "Patil Nivas", "+91 9811100778", 4000, 5, 580, ["patil", "patil ji"]),
    ("ashok-tea-stall", "Ashok Tea Stall", "+91 9811100902", 6000, 45, 2100, ["ashok", "ashok chai", "tea stall"]),
    ("deshmukh-hostel", "Deshmukh Hostel", "+91 9811100311", 8000, 1, 890, ["deshmukh", "hostel"]),
    ("gupta-aunty", "Gupta Aunty", "+91 9811100512", 4000, 9, 640, ["gupta aunty", "gupta ji", "mrs gupta"]),
    ("meena-verma", "Meena Verma", "+91 9811100623", 3500, 14, 420, ["meena", "verma ji"]),
    ("khan-bakery", "Khan Bakery", "+91 9811100734", 7000, 6, 1520, ["khan", "khan bhai", "bakery"]),
    ("joshi-uncle", "Joshi Uncle", "+91 9811100845", 3000, 24, 960, ["joshi", "joshi ji", "joshi uncle"]),
    ("vikram-auto", "Vikram Auto", "+91 9811100956", 4000, 34, 1850, ["vikram", "vikram bhai"]),
    ("pooja-didi", "Pooja Didi", "+91 9811100167", 3000, 2, 310, ["pooja", "pooja didi"]),
    ("neha-apartments", "Neha Apartments", "+91 9811100278", 6000, 11, 740, ["neha", "apartments"]),
    ("ramesh-electrician", "Ramesh Electrician", "+91 9811100389", 3500, 19, 530, ["ramesh", "electrician"]),
    ("sunita-tailor", "Sunita Tailor", "+91 9811100490", 3000, 7, 290, ["sunita", "tailor"]),
    ("suresh-helper", "Suresh Kumar", "+91 9811100501", 2500, 4, 0, ["suresh", "suresh bhai"]),
]


def _poisson_approx(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    # Knuth exact Poisson draw for clean realistic daily variance
    if lam < 20.0:
        import math

        l_bound = math.exp(-lam)
        k = 0
        p = 1.0
        while True:
            k += 1
            p *= rng.random()
            if p <= l_bound:
                return k - 1
    return max(0, int(round(rng.gauss(lam, lam ** 0.5))))


def build_seed_dataset(
    uid: str,
    reference_now: datetime | None = None,
    seed: int = 42,
    days: int = 30,
    profile_type: ShopProfileType = "average",
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    if profile_type not in PROFILE_PARAMS:
        raise ValueError(f"Unknown shop profile '{profile_type}'; expected healthy|average|stressed")

    params = PROFILE_PARAMS[profile_type]
    rng = random.Random(seed)
    now = reference_now or datetime.now(timezone.utc)
    now_iso = now.isoformat()

    profile = {
        "uid": uid,
        "name": params["shop_name"],
        "upi_vpa": "sharmastore@upi",
        "credit_limit_default": 5000.0,
        "profile_type": profile_type,
    }

    products: list[dict[str, Any]] = []
    sku_lookup: dict[str, dict[str, Any]] = {}
    for sku, barcode, name, category, unit, price, cost, base_stock, reorder, daily_rate, aliases in SKU_CATALOG:
        dist_price = round(cost * rng.uniform(0.99, 1.05), 2)
        ondc_price = round(cost * rng.uniform(0.89, 0.96), 2)
        if daily_rate == 0.0:
            adj_stock = max(1, int(round(base_stock * params["dead_stock_mult"]))) if base_stock > 0 else 0
        else:
            adj_stock = max(0, int(round(base_stock * params["stock_mult"])))
        p = {
            "id": sku,
            "sku": sku,
            "barcode": barcode,
            "name": name,
            "aliases": aliases,
            "price": float(price),
            "cost": float(cost),
            "stock": adj_stock,
            "reorder_level": int(reorder),
            "category": category,
            "unit": unit,
            "supplier_quotes": [
                {"supplier": "Local Distributor", "price": dist_price, "is_ondc": False, "lead_time_days": 1},
                {"supplier": "ONDC Direct", "price": ondc_price, "is_ondc": True, "lead_time_days": 2},
            ],
            "updated_at": now_iso,
        }
        products.append(p)
        sku_lookup[sku] = {**p, "_daily_rate": daily_rate}

    customers: list[dict[str, Any]] = []
    entries_by_customer: dict[str, list[dict[str, Any]]] = {}

    for idx, (cid, name, phone, limit, base_aging, base_bal, aliases) in enumerate(CUSTOMER_PROFILES):
        aging_days = max(1, min(params["max_aging_days"], base_aging + params["aging_shift"]))
        target_bal = round(base_bal * params["udhaar_balance_mult"], 2) if base_bal > 0 else 0.0
        eff_limit = max(float(limit), target_bal * 1.15) if target_bal > 0 else float(limit)

        last_entry_dt = now - timedelta(days=aging_days, hours=rng.randint(1, 8))
        created_dt = now - timedelta(days=max(aging_days + 15, 45))
        entries: list[dict[str, Any]] = []

        if target_bal > 0:
            settled = round(rng.choice([200, 300, 500]), 2)
            gross_credit = round(target_bal + settled, 2)
            c1 = round(gross_credit * 0.55, 2)
            c2 = round(gross_credit - c1, 2)
            entries.append({
                "id": f"ent-{idx}-1",
                "type": "credit",
                "amount": c1,
                "ref_sale_id": None,
                "note": "Monthly staples & groceries",
                "ts": (last_entry_dt - timedelta(days=7)).isoformat(),
            })
            entries.append({
                "id": f"ent-{idx}-2",
                "type": "settlement",
                "amount": settled,
                "ref_sale_id": None,
                "note": "Partial UPI payment",
                "ts": (last_entry_dt - timedelta(days=3)).isoformat(),
            })
            entries.append({
                "id": f"ent-{idx}-3",
                "type": "credit",
                "amount": c2,
                "ref_sale_id": None,
                "note": "Counter essentials",
                "ts": last_entry_dt.isoformat(),
            })
        else:
            entries.append({
                "id": f"ent-{idx}-1",
                "type": "credit",
                "amount": 420.0,
                "ref_sale_id": None,
                "note": "Groceries",
                "ts": (now - timedelta(days=10)).isoformat(),
            })
            entries.append({
                "id": f"ent-{idx}-2",
                "type": "settlement",
                "amount": 420.0,
                "ref_sale_id": None,
                "note": "Full cash settlement",
                "ts": last_entry_dt.isoformat(),
            })

        customers.append({
            "id": cid,
            "name": name,
            "aliases": aliases,
            "phone": phone,
            "credit_limit": float(round(eff_limit, 2)),
            "balance": float(target_bal),
            "created_at": created_dt.isoformat(),
            "updated_at": last_entry_dt.isoformat(),
            "last_entry_ts": last_entry_dt.isoformat(),
        })
        entries_by_customer[cid] = entries

    sales: list[dict[str, Any]] = []
    active_skus = [item for item in SKU_CATALOG if item[9] > 0]
    sale_counter = 0

    for day_offset in range(days - 1, -1, -1):
        # Simulate unlogged/offline POS days on stressed shops
        if params["skip_day_prob"] > 0 and rng.random() < params["skip_day_prob"]:
            continue

        day_dt = (now - timedelta(days=day_offset)).replace(hour=9, minute=0, second=0, microsecond=0)
        is_weekend = day_dt.weekday() >= 5
        is_payday = 1 <= day_dt.day <= 5
        is_festival = (day_offset % 30) in {6, 15}

        mult = params["sales_mult"]
        if is_weekend:
            mult *= 1.28
        if is_payday:
            mult *= 1.32
        if is_festival:
            mult *= 1.50
        if params["volatility"] > 0:
            jitter = rng.gauss(1.0, params["volatility"])
            mult *= max(0.35, min(2.2, jitter))

        daily_pool: list[tuple[str, int]] = []
        for sku, _, _, cat, _, _, _, _, _, rate, _ in active_skus:
            cat_mult = mult * (1.35 if is_festival and cat in {"Biscuits & Snacks", "Beverages", "Dairy & Bread"} else 1.0)
            expected = rate * cat_mult
            qty_today = _poisson_approx(rng, expected)
            if qty_today > 0:
                daily_pool.append((sku, qty_today))

        rng.shuffle(daily_pool)
        idx = 0
        while idx < len(daily_pool):
            basket_size = rng.choices([1, 2, 3], weights=[0.45, 0.38, 0.17])[0]
            chunk = daily_pool[idx : idx + basket_size]
            idx += basket_size

            items_out: list[dict[str, Any]] = []
            total = 0.0
            for sku, total_q in chunk:
                unit_q = min(total_q, rng.randint(1, 3))
                p = sku_lookup[sku]
                line_total = round(p["price"] * unit_q, 2)
                total = round(total + line_total, 2)
                items_out.append({
                    "sku": sku,
                    "barcode": p["barcode"],
                    "name": p["name"],
                    "qty": unit_q,
                    "price": p["price"],
                    "cost": p["cost"],
                    "line_total": line_total,
                })

            sale_counter += 1
            hour = rng.randint(8, 21)
            minute = rng.randint(0, 59)
            ts = day_dt.replace(hour=hour, minute=minute)
            if ts > now:
                ts = now - timedelta(minutes=rng.randint(5, 180))
            mode = rng.choices(["cash", "upi", "udhaar"], weights=params["payment_weights"])[0]
            cid = rng.choice(customers[:12])["id"] if mode == "udhaar" else None
            sales.append({
                "id": f"seed-sale-{sale_counter:04d}",
                "items": items_out,
                "total": total,
                "payment": {"mode": mode, "upi_ref": f"UPI{sale_counter:06d}" if mode == "upi" else None},
                "customer_id": cid,
                "idempotency_key": f"seed-idem-{sale_counter:04d}",
                "ts": ts.isoformat(),
            })

    return profile, products, customers, sales, entries_by_customer


def seed_shop_data(
    store: ShopStore,
    reference_now: datetime | None = None,
    seed: int = 42,
    days: int = 30,
    reset: bool = True,
    profile_type: ShopProfileType = "average",
) -> dict[str, int]:
    if reset:
        store.reset_shop()
    profile, products, customers, sales, entries_by_customer = build_seed_dataset(
        uid=store.uid,
        reference_now=reference_now,
        seed=seed,
        days=days,
        profile_type=profile_type,
    )
    store.bulk_seed(profile, products, customers, sales, entries_by_customer)
    return {
        "products": len(products),
        "customers": len(customers),
        "sales": len(sales),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic Kirana OS shop data.")
    parser.add_argument("--uid", default="demo-shop", help="Firebase UID / shop ID to seed")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--days", type=int, default=30, help="Days of historical sales")
    parser.add_argument(
        "--profile",
        default="average",
        choices=["healthy", "average", "stressed"],
        help="Shop financial profile (healthy|average|stressed)",
    )
    parser.add_argument("--no-reset", action="store_true", help="Do not clear existing shop data first")
    args = parser.parse_args()

    store = create_shop_store(args.uid)
    counts = seed_shop_data(
        store,
        seed=args.seed,
        days=args.days,
        reset=not args.no_reset,
        profile_type=args.profile,
    )
    print(
        f"Seeded shop '{args.uid}' (profile={args.profile}): {counts['products']} SKUs, "
        f"{counts['customers']} Udhaar customers, {counts['sales']} sales over {args.days} days."
    )


if __name__ == "__main__":
    main()
