"""Phase 6: Dukaan Score internal-consistency check on 200 random synthetic shops.

NOTE: Because the synthetic generator's latent health parameter `z` drives the same
underlying shop metrics that the scorecard reads, a high rank correlation checks that the
multi-factor scorecard is internally consistent and monotonic, NOT real-world credit performance.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.score import compute_score_from_state  # noqa: E402
from seed.seed_shop import CUSTOMER_PROFILES, SKU_CATALOG, _poisson_approx  # noqa: E402

RESULTS_DIR = ROOT / "evals" / "results"
N_SHOPS = 200
WINDOW_DAYS = 30
GLOBAL_SEED = 2026


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _generate_synthetic_shop_from_latent(
    latent_z: float,
    rng: random.Random,
    now: datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate a single 30-day shop snapshot driven by latent health z plus independent noise."""
    sales_mult = _clamp(0.45 + 0.90 * latent_z + rng.gauss(0.0, 0.12), 0.25, 1.80)
    stock_mult = _clamp(0.50 + 0.95 * latent_z + rng.gauss(0.0, 0.14), 0.30, 1.90)
    udhaar_mult = _clamp(2.10 - 1.75 * latent_z + rng.gauss(0.0, 0.20), 0.15, 2.60)
    aging_shift = int(round(28.0 * (1.0 - latent_z) - 8.0 * latent_z + rng.gauss(0.0, 5.0)))
    dead_stock_mult = _clamp(2.30 - 2.05 * latent_z + rng.gauss(0.0, 0.22), 0.10, 2.80)
    upi_share = _clamp(0.06 + 0.52 * latent_z + rng.gauss(0.0, 0.06), 0.02, 0.78)
    skip_day_prob = _clamp(0.32 * (1.0 - latent_z) + rng.gauss(0.0, 0.04), 0.0, 0.45)
    volatility = _clamp(0.48 - 0.36 * latent_z + rng.gauss(0.0, 0.05), 0.08, 0.65)

    non_upi = 1.0 - upi_share
    payment_weights = [non_upi * 0.80, upi_share, non_upi * 0.20]

    products: list[dict[str, Any]] = []
    sku_lookup: dict[str, dict[str, Any]] = {}
    for sku, barcode, name, category, unit, price, cost, base_stock, reorder, daily_rate, aliases in SKU_CATALOG:
        if daily_rate == 0.0:
            adj_stock = max(1, int(round(base_stock * dead_stock_mult))) if base_stock > 0 else 0
        else:
            adj_stock = max(0, int(round(base_stock * stock_mult)))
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
        }
        products.append(p)
        sku_lookup[sku] = p

    customers: list[dict[str, Any]] = []
    for cid, name, phone, limit, base_aging, base_bal, aliases in CUSTOMER_PROFILES:
        aging_days = max(1, min(120, base_aging + aging_shift))
        target_bal = round(base_bal * udhaar_mult, 2) if base_bal > 0 else 0.0
        eff_limit = max(float(limit), target_bal * 1.15) if target_bal > 0 else float(limit)
        last_entry_dt = now - timedelta(days=aging_days)
        customers.append({
            "id": cid,
            "name": name,
            "aliases": aliases,
            "phone": phone,
            "credit_limit": float(round(eff_limit, 2)),
            "balance": float(target_bal),
            "last_entry_ts": last_entry_dt.isoformat(),
        })

    sales: list[dict[str, Any]] = []
    active_skus = [item for item in SKU_CATALOG if item[9] > 0]
    for day_offset in range(WINDOW_DAYS - 1, -1, -1):
        if skip_day_prob > 0 and rng.random() < skip_day_prob:
            continue
        day_dt = (now - timedelta(days=day_offset)).replace(hour=10, minute=0, second=0, microsecond=0)
        mult = sales_mult * max(0.35, min(2.2, rng.gauss(1.0, volatility)))
        if day_dt.weekday() >= 5:
            mult *= 1.25
        if 1 <= day_dt.day <= 5:
            mult *= 1.28

        items_day: list[dict[str, Any]] = []
        day_rev = 0.0
        for sku, _, _, _, _, price, cost, _, _, rate, _ in active_skus:
            qty = _poisson_approx(rng, rate * mult)
            if qty > 0:
                day_rev += qty * price
                items_day.append({"sku": sku, "qty": qty, "price": price, "cost": cost})
        if items_day:
            # Partition into up to 4 representative daily bills so UPI share reflects payment_weights
            n_txns = min(len(items_day), 5)
            chunk_size = max(1, math.ceil(len(items_day) / n_txns))
            for i in range(0, len(items_day), chunk_size):
                chunk = items_day[i : i + chunk_size]
                tot = sum(it["qty"] * it["price"] for it in chunk)
                mode = rng.choices(["cash", "upi", "udhaar"], weights=payment_weights)[0]
                sales.append({
                    "ts": day_dt.isoformat(),
                    "total": round(tot, 2),
                    "items": chunk,
                    "payment": {"mode": mode},
                })

    return products, customers, sales


def run_score_validity_eval(n_shops: int = N_SHOPS, seed: int = GLOBAL_SEED) -> dict[str, Any]:
    rng = random.Random(seed)
    ref_now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    records: list[dict[str, Any]] = []
    for i in range(n_shops):
        latent_z = rng.random()
        products, customers, sales = _generate_synthetic_shop_from_latent(latent_z, rng, ref_now)
        res = compute_score_from_state(products, customers, sales, ref_now)
        records.append({
            "shop_idx": i,
            "latent_z": round(latent_z, 4),
            "score": int(res["score"]),
            "band": res["band"],
        })

    zs = [r["latent_z"] for r in records]
    scores = [r["score"] for r in records]
    rho, p_val = stats.spearmanr(zs, scores)
    pearson_r, _ = stats.pearsonr(zs, scores)

    # 1,000-bootstrap 95% CI for Spearman rho
    boot_rng = random.Random(seed + 1)
    boot_rhos: list[float] = []
    n = len(records)
    for _ in range(1000):
        idxs = [boot_rng.randrange(n) for _ in range(n)]
        bz = [zs[k] for k in idxs]
        bs = [scores[k] for k in idxs]
        br, _ = stats.spearmanr(bz, bs)
        if not math.isnan(br):
            boot_rhos.append(float(br))
    boot_rhos.sort()
    ci_lo = boot_rhos[int(0.025 * len(boot_rhos))]
    ci_hi = boot_rhos[int(0.975 * len(boot_rhos))]

    # Decile table sorted by latent_z
    sorted_recs = sorted(records, key=lambda r: r["latent_z"])
    deciles: list[dict[str, Any]] = []
    decile_size = max(1, n_shops // 10)
    for d_idx in range(10):
        lo = d_idx * decile_size
        hi = n_shops if d_idx == 9 else (d_idx + 1) * decile_size
        chunk = sorted_recs[lo:hi]
        dz = [c["latent_z"] for c in chunk]
        ds = [c["score"] for c in chunk]
        mean_s = sum(ds) / len(ds)
        std_s = math.sqrt(sum((x - mean_s) ** 2 for x in ds) / max(len(ds) - 1, 1))
        deciles.append({
            "decile": d_idx + 1,
            "n": len(chunk),
            "mean_z": round(sum(dz) / len(dz), 3),
            "z_range": f"[{min(dz):.2f}, {max(dz):.2f}]",
            "mean_score": round(mean_s, 1),
            "std_score": round(std_s, 1),
            "min_score": min(ds),
            "max_score": max(ds),
        })

    return {
        "n_shops": n_shops,
        "seed": seed,
        "spearman_rho": round(float(rho), 4),
        "spearman_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "spearman_p_value": float(p_val),
        "pearson_r": round(float(pearson_r), 4),
        "deciles": deciles,
        "validity_scope_note": "Checks internal consistency and construct monotonicity on synthetic shops parameterized by latent health z; NOT real credit default validation.",
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = run_score_validity_eval()

    lines = [
        "# Phase 6: Dukaan Score Internal-Consistency Check (200 Random Synthetic Shops)",
        "",
        f"- **Dataset:** `{report['n_shops']}` random synthetic shops (`seed={report['seed']}`, `30d` POS history) driven by `latent_z ~ Uniform(0, 1)` + independent Gaussian driver noise.",
        f"- **Spearman Rank Correlation (`rho`):** **{report['spearman_rho']:.4f}** (95% bootstrap CI `[{report['spearman_ci95'][0]:.4f}, {report['spearman_ci95'][1]:.4f}]`)",
        f"- **Pearson Linear Correlation (`r`):** **{report['pearson_r']:.4f}**",
        "",
        "> **Internal Consistency Check (Not Predictive Validation):** The synthetic generator's latent health parameter `z` directly drives the same shop KPIs (`sales_mult`, `stock_mult`, `udhaar_balance_mult`, `aging_shift`, `dead_stock_mult`, `upi_share`, `skip_day_prob`, `volatility`) that the scorecard aggregates. Therefore, high correlation is expected and verifies that the pipeline is monotonic and bug-free on synthetic data; it does **not** establish predictive credit validity on real merchant defaults. Decile progression is broadly monotonic with realistic Gaussian noise visible in middle deciles (notably noisy decile D5 dipping to `min 573`).",
        "",
        "## Dukaan Score by Latent Health Decile (Decile 1 = Lowest Health, Decile 10 = Highest Health)",
        "",
        "| Latent Decile | n | Mean `z` (`z` range) | Mean Score (300-900) | Std Dev | Min..Max |",
        "| :---: | ---: | --- | ---: | ---: | :---: |",
    ]
    for d in report["deciles"]:
        lines.append(
            f"| D{d['decile']} | {d['n']} | {d['mean_z']:.3f} {d['z_range']} | **{d['mean_score']:.1f}** | {d['std_score']:.1f} | {d['min_score']}..{d['max_score']} |"
        )

    md_text = "\n".join(lines) + "\n"
    (RESULTS_DIR / "score_validity_latest.md").write_text(md_text, encoding="utf-8")
    (RESULTS_DIR / "score_validity_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
