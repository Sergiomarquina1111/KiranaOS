"""Phase 2 Voice-to-Cart Evaluation Suite (dev threshold tuning + held-out test ablation)."""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from typing import Any

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402
from app.core.llm import GeminiProvider, LLMGateway, OllamaProvider, ReplayCache  # noqa: E402
from app.core.tenancy import InMemoryShopStore, MemoryDatabase  # noqa: E402
from app.services.voice.router import route_voice_parse  # noqa: E402
from seed.seed_shop import seed_shop_data  # noqa: E402

EVAL_DIR = pathlib.Path(__file__).resolve().parent
GOLD_PATH = EVAL_DIR / "voice_gold.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
CACHE_PATH = EVAL_DIR / "cache" / "llm_replay.json"


def load_gold(path: pathlib.Path = GOLD_PATH) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = (len(s) - 1) * (p / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(s[lo], 2)
    return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 2)


def score_prediction(gold: dict[str, Any], pred: dict[str, Any]) -> dict[str, Any]:
    gold_items = {it["sku"]: it["qty"] for it in gold["items"]}
    pred_items = {it["sku"]: it["qty"] for it in pred["items"]}

    gold_skus = set(gold_items.keys())
    pred_skus = set(pred_items.keys())

    if not gold_skus and not pred_skus:
        f1 = 1.0
        qty_acc = 1.0
    elif not gold_skus or not pred_skus:
        f1 = 0.0
        qty_acc = 0.0
    else:
        tp = len(gold_skus & pred_skus)
        prec = tp / len(pred_skus)
        rec = tp / len(gold_skus)
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        exact_qty_hits = sum(1 for sku in (gold_skus & pred_skus) if gold_items[sku] == pred_items[sku])
        qty_acc = exact_qty_hits / len(gold_skus)

    pay_ok = float(pred["payment"] == gold["payment"])
    cust_ok = float(pred.get("customer_id") == gold.get("customer_id"))
    exact_cart = float(gold_items == pred_items and pay_ok == 1.0 and cust_ok == 1.0)

    return {
        "item_f1": f1,
        "qty_acc": qty_acc,
        "payment_acc": pay_ok,
        "customer_acc": cust_ok,
        "exact_cart": exact_cart,
    }


def evaluate_split(
    rows: list[dict[str, Any]],
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    mode: str,
    threshold: float,
    gateway: LLMGateway,
) -> dict[str, Any]:
    per_row = []
    latencies: list[float] = []
    total_cost = 0.0
    escalated_n = 0
    llm_called_n = 0

    for row in rows:
        pred = route_voice_parse(
            utterance=row["utterance"],
            products=products,
            customers=customers,
            mode=mode,  # type: ignore[arg-type]
            threshold=threshold,
            gateway=gateway,
        )
        m = score_prediction(row, pred)
        per_row.append({**m, "id": row["id"], "category": row["category"], "pred": pred})
        latencies.append(float(pred["latency_ms"]))
        total_cost += float(pred["est_cost_usd"])
        if pred["escalated"]:
            escalated_n += 1
        if pred["llm_called"]:
            llm_called_n += 1

    n = max(1, len(rows))
    return {
        "n": len(rows),
        "item_f1": round(sum(r["item_f1"] for r in per_row) / n, 4),
        "qty_acc": round(sum(r["qty_acc"] for r in per_row) / n, 4),
        "payment_acc": round(sum(r["payment_acc"] for r in per_row) / n, 4),
        "customer_acc": round(sum(r["customer_acc"] for r in per_row) / n, 4),
        "exact_cart_match": round(sum(r["exact_cart"] for r in per_row) / n, 4),
        "escalated_pct": round(100.0 * escalated_n / n, 1),
        "llm_call_pct": round(100.0 * llm_called_n / n, 1),
        "p50_ms": _percentile(latencies, 50),
        "p95_ms": _percentile(latencies, 95),
        "est_cost_per_1k": round((total_cost / n) * 1000.0, 4),
        "per_row": per_row,
    }


def tune_threshold_on_dev(
    dev_rows: list[dict[str, Any]],
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    gateway: LLMGateway,
) -> tuple[float, list[dict[str, Any]]]:
    thresholds = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.78, 0.82, 0.88]
    # Run highest threshold first so any live calls populate replay cache once
    ordered = sorted(thresholds, reverse=True)
    results_by_th: dict[float, dict[str, Any]] = {}
    for idx, th in enumerate(ordered):
        print(f"[dev-tune] threshold={th:.2f} ({idx + 1}/{len(ordered)})...", flush=True)
        gw = gateway if idx == 0 else LLMGateway(
            primary=gateway.primary,
            tier3=gateway.tier3,
            cache=gateway.cache,
            mode="replay" if gateway.mode == "live" else gateway.mode,
        )
        res = evaluate_split(dev_rows, products, customers, mode="cascade", threshold=th, gateway=gw)
        non_esc = [r for r in res["per_row"] if not r["pred"]["escalated"]]
        coverage = round(100.0 * len(non_esc) / max(1, len(dev_rows)), 1)
        t1_prec = round(sum(r["exact_cart"] for r in non_esc) / len(non_esc), 4) if non_esc else 1.0
        results_by_th[th] = {
            "threshold": th,
            "tier1_coverage_pct": coverage,
            "tier1_precision": t1_prec,
            "cascade_item_f1": res["item_f1"],
            "cascade_exact_cart": res["exact_cart_match"],
            "escalated_pct": res["escalated_pct"],
            "llm_call_pct": res["llm_call_pct"],
        }

    curve = [results_by_th[th] for th in thresholds]
    best = max(
        curve,
        key=lambda c: (c["cascade_exact_cart"], c["cascade_item_f1"], -c["escalated_pct"]),
    )
    return float(best["threshold"]), curve


def list_local_ollama_models() -> list[str]:
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(f"{config.OLLAMA_BASE_URL}/api/tags")
            resp.raise_for_status()
            names = [m["name"] for m in resp.json().get("models", [])]
            usable = []
            for name in names:
                try:
                    check = client.post(f"{config.OLLAMA_BASE_URL}/api/show", json={"model": name}, timeout=3.0)
                    if check.status_code == 200:
                        usable.append(name)
                except Exception:
                    continue
            return usable
    except Exception:
        return []


def run_voice_eval(llm_mode: str | None = None) -> dict[str, Any]:
    rows = load_gold()
    dev_rows = [r for r in rows if r["split"] == "dev"]
    test_rows = [r for r in rows if r["split"] == "test"]

    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "eval-shop")
    seed_shop_data(store, seed=42, days=30)
    products = store.list_products()
    customers = store.list_customers()

    cache = ReplayCache(CACHE_PATH)
    installed_models = list_local_ollama_models()
    chosen_mode = llm_mode or ("live" if installed_models else config.LLM_MODE)

    # Pick primary installed model among target list or fallback to configured default
    preferred = ["qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b", "llama3.1:8b", "gemma2:2b"]
    primary_model = next((m for m in preferred if m in installed_models), config.OLLAMA_MODEL)
    primary_gw = LLMGateway(
        primary=OllamaProvider(model=primary_model),
        tier3=GeminiProvider() if config.GEMINI_API_KEY else None,
        cache=cache,
        mode=chosen_mode,
    )

    # 1. Tune threshold strictly on dev split (60 rows)
    best_thresh, dev_curve = tune_threshold_on_dev(dev_rows, products, customers, primary_gw)

    # 2. Evaluate strictly on held-out test split (40 rows)
    ablation = {}
    for label, mode_arg in [
        ("Tier1-only", "tier1_only"),
        ("LLM-only", "llm_only"),
        ("Cascade", "cascade"),
    ]:
        print(f"[test-ablation] running {label} (mode={chosen_mode})...", flush=True)
        res = evaluate_split(test_rows, products, customers, mode=mode_arg, threshold=best_thresh, gateway=primary_gw)
        ablation[label] = {k: v for k, v in res.items() if k != "per_row"}

    # 3. Model comparison on held-out test split (LLM-only & Cascade)
    target_models = ["qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b"]
    for m in installed_models:
        if m not in target_models:
            target_models.append(m)

    model_comparison: list[dict[str, Any]] = []
    for model_name in target_models:
        if model_name in installed_models and chosen_mode in {"live", "replay"}:
            if model_name == primary_model:
                res_llm = ablation["LLM-only"]
                res_cas = ablation["Cascade"]
            else:
                print(f"[model-compare] evaluating {model_name}...", flush=True)
                gw = LLMGateway(primary=OllamaProvider(model=model_name), cache=cache, mode=chosen_mode)
                res_llm = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=gw)
                res_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=gw)
            model_comparison.append({
                "model": f"ollama/{model_name}",
                "status": "evaluated",
                "llm_only_item_f1": res_llm["item_f1"],
                "llm_only_exact": res_llm["exact_cart_match"],
                "cascade_item_f1": res_cas["item_f1"],
                "cascade_exact": res_cas["exact_cart_match"],
                "p50_ms": res_cas["p50_ms"],
                "p95_ms": res_cas["p95_ms"],
                "cost_per_1k": res_cas["est_cost_per_1k"],
            })
        else:
            model_comparison.append({
                "model": f"ollama/{model_name}",
                "status": "not pulled locally",
            })

    # Always include deterministic fallback baseline (`LLM_MODE=off`)
    off_gw = LLMGateway(cache=cache, mode="off")
    off_llm = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=off_gw)
    off_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=off_gw)
    model_comparison.append({
        "model": "deterministic-fallback (LLM_MODE=off)",
        "status": "evaluated",
        "llm_only_item_f1": off_llm["item_f1"],
        "llm_only_exact": off_llm["exact_cart_match"],
        "cascade_item_f1": off_cas["item_f1"],
        "cascade_exact": off_cas["exact_cart_match"],
        "p50_ms": off_cas["p50_ms"],
        "p95_ms": off_cas["p95_ms"],
        "cost_per_1k": 0.0,
    })

    if config.GEMINI_API_KEY:
        gem_gw = LLMGateway(primary=GeminiProvider(), cache=cache, mode=chosen_mode)
        gem_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=gem_gw)
        gem_llm = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=gem_gw)
        model_comparison.append({
            "model": f"gemini/{config.GEMINI_MODEL}",
            "status": "evaluated",
            "llm_only_item_f1": gem_llm["item_f1"],
            "llm_only_exact": gem_llm["exact_cart_match"],
            "cascade_item_f1": gem_cas["item_f1"],
            "cascade_exact": gem_cas["exact_cart_match"],
            "p50_ms": gem_cas["p50_ms"],
            "p95_ms": gem_cas["p95_ms"],
            "cost_per_1k": gem_cas["est_cost_per_1k"],
        })
    else:
        model_comparison.append({
            "model": f"gemini/{config.GEMINI_MODEL}",
            "status": "skipped (GEMINI_API_KEY not set)",
        })

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "llm_mode": chosen_mode,
        "primary_model": primary_model,
        "installed_ollama_models": installed_models,
        "dev_rows": len(dev_rows),
        "test_rows": len(test_rows),
        "tuned_threshold": best_thresh,
        "dev_curve": dev_curve,
        "test_ablation": ablation,
        "model_comparison": model_comparison,
    }
    (RESULTS_DIR / "voice_eval.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write dev precision/coverage curve
    curve_lines = [
        "# Voice Cascade Precision / Coverage Curve (Dev Split, n=60)",
        "",
        f"Selected threshold on dev: **{best_thresh}**",
        "",
        "| Threshold | Tier1 Coverage % | Tier1 Precision | Cascade Item F1 | Cascade Exact Cart | Escalated % |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for c in dev_curve:
        curve_lines.append(
            f"| {c['threshold']:.2f} | {c['tier1_coverage_pct']:.1f}% | {c['tier1_precision']:.3f} | "
            f"{c['cascade_item_f1']:.3f} | {c['cascade_exact_cart']:.3f} | {c['escalated_pct']:.1f}% |"
        )
    (RESULTS_DIR / "voice_dev_curve.md").write_text("\n".join(curve_lines) + "\n", encoding="utf-8")

    # Write main markdown report
    md_lines = [
        "# Kirana OS v2 Eval Report (Phase 2 Voice Cascade)",
        "",
        "- **Dataset:** `voice_gold.jsonl` (100 rows: 60 dev, 40 held-out test, seed=42)",
        f"- **LLM Mode:** `{chosen_mode}` | **Primary Model:** `{primary_model}`",
        f"- **Tuned Threshold (on dev only):** `{best_thresh}`",
        "",
        "## Test Set Ablation (n=40 held-out)",
        "",
        "| Strategy | Item F1 | Qty Acc | Payment Acc | Customer Acc | Exact Cart | Escalated % | LLM Call % | p50 (ms) | p95 (ms) | Est Cost / 1k |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, m in ablation.items():
        md_lines.append(
            f"| {label} | {m['item_f1']:.3f} | {m['qty_acc']:.3f} | {m['payment_acc']:.3f} | "
            f"{m['customer_acc']:.3f} | {m['exact_cart_match']:.3f} | {m['escalated_pct']:.1f}% | "
            f"{m['llm_call_pct']:.1f}% | {m['p50_ms']:.2f} | {m['p95_ms']:.2f} | ${m['est_cost_per_1k']:.4f} |"
        )

    md_lines.extend([
        "",
        "## Model Comparison (Test Split, n=40)",
        "",
        "| Model | Status | LLM-only Item F1 | LLM-only Exact | Cascade Item F1 | Cascade Exact | p50 (ms) | p95 (ms) | Cost / 1k |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in model_comparison:
        if row["status"] != "evaluated":
            md_lines.append(f"| {row['model']} | {row['status']} | - | - | - | - | - | - | - |")
        else:
            md_lines.append(
                f"| {row['model']} | {row['status']} | {row['llm_only_item_f1']:.3f} | "
                f"{row['llm_only_exact']:.3f} | {row['cascade_item_f1']:.3f} | "
                f"{row['cascade_exact']:.3f} | {row['p50_ms']:.2f} | {row['p95_ms']:.2f} | ${row['cost_per_1k']:.4f} |"
            )

    report = "\n".join(md_lines) + "\n"
    (RESULTS_DIR / "latest.md").write_text(report, encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 2 voice parse evaluation.")
    parser.add_argument("--mode", default=None, choices=["live", "replay", "off"])
    args = parser.parse_args()
    run_voice_eval(llm_mode=args.mode)
    print((RESULTS_DIR / "latest.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
