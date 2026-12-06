"""Phase 2.5 Honest Voice-to-Cart Evaluation Suite.

Features:
- Honest labeling (never labels LLM_MODE=off as "LLM-only")
- Dev-only threshold tuning (60 rows), held-out templated test (40 rows)
- Separate human-written held-out table (backend/evals/voice_gold_human.jsonl) when supplied
- 1000-sample bootstrap 95% confidence intervals for Item F1 and Exact Cart
- Real LLM Call %, Schema Fail %, Fallback %, p50/p95, and Cold vs Warm latency reporting
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys
import time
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
HUMAN_GOLD_PATH = EVAL_DIR / "voice_gold_human.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
CACHE_PATH = EVAL_DIR / "cache" / "llm_replay.json"


def load_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_gold(path: pathlib.Path = GOLD_PATH) -> list[dict[str, Any]]:
    return load_jsonl(path)


def bootstrap_ci(
    values: list[float],
    n_boot: int = 1000,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Return (mean, ci_low_95, ci_high_95) using percentile bootstrap."""
    if not values:
        return 0.0, 0.0, 0.0
    n = len(values)
    mean = sum(values) / n
    if n == 1:
        return round(mean, 4), round(mean, 4), round(mean, 4)
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * (n_boot - 1))]
    hi = means[int(0.975 * (n_boot - 1))]
    return round(mean, 4), round(lo, 4), round(hi, 4)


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
    gold_items = {it["sku"]: it["qty"] for it in gold.get("items", [])}
    pred_items = {it["sku"]: it["qty"] for it in pred.get("items", [])}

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
        exact_qty_hits = sum(
            1 for sku in (gold_skus & pred_skus) if gold_items[sku] == pred_items[sku]
        )
        qty_acc = exact_qty_hits / len(gold_skus)

    pay_ok = float(pred["payment"] == gold.get("payment", "cash"))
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
    schema_fail_n = 0
    fallback_n = 0

    for idx, row in enumerate(rows, start=1):
        pred = route_voice_parse(
            utterance=row["utterance"],
            products=products,
            customers=customers,
            mode=mode,  # type: ignore[arg-type]
            threshold=threshold,
            gateway=gateway,
        )
        if gateway.mode == "live" and mode in {"llm_only", "cascade"} and (idx % 10 == 0 or idx == len(rows)):
            print(f"  [eval {mode}] {idx}/{len(rows)} rows processed...", flush=True)
        m = score_prediction(row, pred)
        per_row.append({**m, "id": row.get("id", ""), "category": row.get("category", "human"), "pred": pred})
        latencies.append(float(pred["latency_ms"]))
        total_cost += float(pred["est_cost_usd"])
        if pred["escalated"]:
            escalated_n += 1
        if pred["llm_called"]:
            llm_called_n += 1
        if pred.get("schema_failed"):
            schema_fail_n += 1
        if pred.get("used_fallback"):
            fallback_n += 1

    n = max(1, len(rows))
    f1_vals = [r["item_f1"] for r in per_row]
    exact_vals = [r["exact_cart"] for r in per_row]
    f1_mean, f1_lo, f1_hi = bootstrap_ci(f1_vals)
    ex_mean, ex_lo, ex_hi = bootstrap_ci(exact_vals)

    return {
        "n": len(rows),
        "item_f1": f1_mean,
        "item_f1_ci": [f1_lo, f1_hi],
        "qty_acc": round(sum(r["qty_acc"] for r in per_row) / n, 4),
        "payment_acc": round(sum(r["payment_acc"] for r in per_row) / n, 4),
        "customer_acc": round(sum(r["customer_acc"] for r in per_row) / n, 4),
        "exact_cart_match": ex_mean,
        "exact_cart_ci": [ex_lo, ex_hi],
        "escalated_pct": round(100.0 * escalated_n / n, 1),
        "llm_call_pct": round(100.0 * llm_called_n / n, 1),
        "schema_fail_pct": round(100.0 * schema_fail_n / n, 1),
        "fallback_pct": round(100.0 * fallback_n / n, 1),
        "p50_ms": _percentile(latencies, 50),
        "p95_ms": _percentile(latencies, 95),
        "est_cost_per_1k": round((total_cost / n) * 1000.0, 4),
        "per_row": per_row,
    }


def strategy_labels(llm_mode: str, model_name: str) -> list[tuple[str, str]]:
    """Return honest strategy display labels for the active LLM_MODE."""
    if llm_mode == "off":
        return [
            ("Tier1-only", "tier1_only"),
            ("Deterministic Tier2 (LLM off)", "llm_only"),
            ("Cascade (LLM off)", "cascade"),
        ]
    return [
        ("Tier1-only", "tier1_only"),
        (f"LLM-only ({model_name})", "llm_only"),
        (f"Cascade ({model_name})", "cascade"),
    ]


def tune_threshold_on_dev(
    dev_rows: list[dict[str, Any]],
    products: list[dict[str, Any]],
    customers: list[dict[str, Any]],
    gateway: LLMGateway,
) -> tuple[float, list[dict[str, Any]]]:
    thresholds = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.78, 0.82, 0.88]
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


def measure_cold_vs_warm_ollama(model_name: str) -> dict[str, Any]:
    """Unload model first, measure cold load + inference ms, then warm inference ms."""
    provider = OllamaProvider(model=model_name, timeout=60.0)
    try:
        with httpx.Client(timeout=10.0) as client:
            client.post(
                f"{provider.base_url}/api/chat",
                json={"model": model_name, "messages": [{"role": "user", "content": "hi"}], "keep_alive": 0, "stream": False},
            )
    except Exception:
        pass
    time.sleep(0.5)
    cold_ms = provider.warm_up(timeout=60.0)
    warm_ms = provider.warm_up(timeout=30.0)
    return {"model": model_name, "cold_ms": cold_ms, "warm_ms": warm_ms}


def _format_ci(mean: float, ci: list[float]) -> str:
    return f"{mean:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def _render_ablation_section(title: str, n: int, rows_dict: dict[str, dict[str, Any]]) -> list[str]:
    lines = [
        f"## {title} (n={n})",
        "",
        "| Strategy | n | Item F1 (95% CI) | Qty Acc | Payment Acc | Customer Acc | Exact Cart (95% CI) | Escalated % | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |",
        "|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, m in rows_dict.items():
        lines.append(
            f"| {label} | {m['n']} | {_format_ci(m['item_f1'], m['item_f1_ci'])} | "
            f"{m['qty_acc']:.3f} | {m['payment_acc']:.3f} | {m['customer_acc']:.3f} | "
            f"{_format_ci(m['exact_cart_match'], m['exact_cart_ci'])} | "
            f"{m['escalated_pct']:.1f}% | {m['llm_call_pct']:.1f}% | "
            f"{m['schema_fail_pct']:.1f}% | {m['fallback_pct']:.1f}% | "
            f"{m['p50_ms']:.2f} | {m['p95_ms']:.2f} | ${m['est_cost_per_1k']:.4f} |"
        )
    lines.append("")
    return lines


def run_voice_eval(
    llm_mode: str | None = None,
    gold_path: pathlib.Path = GOLD_PATH,
    human_gold_path: pathlib.Path = HUMAN_GOLD_PATH,
    results_dir: pathlib.Path = RESULTS_DIR,
    cache_path: pathlib.Path = CACHE_PATH,
    target_models_override: list[str] | None = None,
) -> dict[str, Any]:
    rows = load_gold(gold_path)
    dev_rows = [r for r in rows if r["split"] == "dev"]
    test_rows = [r for r in rows if r["split"] == "test"]
    human_rows = load_jsonl(human_gold_path)

    db = MemoryDatabase(persist_path=None)
    store = InMemoryShopStore(db, "eval-shop")
    seed_shop_data(store, seed=42, days=30)
    products = store.list_products()
    customers = store.list_customers()

    cache = ReplayCache(cache_path)
    installed_models = list_local_ollama_models() if (llm_mode or config.LLM_MODE) != "off" else []
    chosen_mode = llm_mode or ("live" if installed_models else config.LLM_MODE)

    preferred = ["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b", "gemma2:2b"]
    primary_model = next((m for m in preferred if m in installed_models), config.OLLAMA_MODEL)

    cold_warm_rows: list[dict[str, Any]] = []
    if chosen_mode == "live" and primary_model in installed_models:
        print(f"[warmup] measuring cold vs warm latency for {primary_model}...", flush=True)
        cold_warm_rows.append(measure_cold_vs_warm_ollama(primary_model))

    primary_gw = LLMGateway(
        primary=OllamaProvider(model=primary_model),
        tier3=GeminiProvider() if config.GEMINI_API_KEY else None,
        cache=cache,
        mode=chosen_mode,
        read_cache_in_live=True,
    )

    # 1. Tune threshold strictly on dev split (60 rows)
    best_thresh, dev_curve = tune_threshold_on_dev(dev_rows, products, customers, primary_gw)

    # 2. Evaluate strictly on templated held-out test split (n=40)
    labels = strategy_labels(chosen_mode, primary_model if chosen_mode != "off" else "off")
    templated_ablation: dict[str, dict[str, Any]] = {}
    for label, mode_arg in labels:
        print(f"[test-ablation] {label} (n={len(test_rows)})...", flush=True)
        res = evaluate_split(test_rows, products, customers, mode=mode_arg, threshold=best_thresh, gateway=primary_gw)
        templated_ablation[label] = {k: v for k, v in res.items() if k != "per_row"}

    # 3. Evaluate separately on externally authored held-out set when supplied (NEVER tuned on it)
    human_ablation: dict[str, dict[str, Any]] = {}
    human_failures: dict[str, list[dict[str, Any]]] = {}
    if human_rows:
        row_lookup = {r.get("id", ""): r for r in human_rows}
        for label, mode_arg in labels:
            print(f"[human-eval] {label} (n={len(human_rows)})...", flush=True)
            res = evaluate_split(human_rows, products, customers, mode=mode_arg, threshold=best_thresh, gateway=primary_gw)
            human_ablation[label] = {k: v for k, v in res.items() if k != "per_row"}
            fails = []
            for pr in res["per_row"]:
                if pr["exact_cart"] < 1.0:
                    gold = row_lookup.get(pr["id"], {})
                    pred = pr["pred"]
                    fails.append({
                        "id": pr["id"],
                        "category": pr["category"],
                        "utterance": gold.get("utterance", ""),
                        "gold_items": gold.get("items", []),
                        "pred_items": pred.get("items", []),
                        "gold_payment": gold.get("payment", "cash"),
                        "pred_payment": pred.get("payment"),
                        "gold_customer": gold.get("customer_id"),
                        "pred_customer": pred.get("customer_id"),
                        "item_f1": round(pr["item_f1"], 3),
                        "confidence": pred.get("confidence"),
                        "escalated": pred.get("escalated"),
                        "llm_called": pred.get("llm_called"),
                        "unknown_items_pred": pred.get("unknown_items", []),
                    })
            human_failures[label] = fails

    # 4. Model comparison on templated test split (+ human split if available)
    compare_candidates = list(target_models_override) if target_models_override else ["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b"]
    if target_models_override is None:
        for m in installed_models:
            if m not in compare_candidates:
                compare_candidates.append(m)

    model_comparison: list[dict[str, Any]] = []
    for model_name in compare_candidates:
        if model_name in installed_models and chosen_mode in {"live", "replay"}:
            if model_name == primary_model:
                res_llm = templated_ablation[labels[1][0]]
                res_cas = templated_ablation[labels[2][0]]
            else:
                if chosen_mode == "live":
                    print(f"[warmup] measuring cold vs warm latency for {model_name}...", flush=True)
                    cold_warm_rows.append(measure_cold_vs_warm_ollama(model_name))
                print(f"[model-compare] evaluating {model_name}...", flush=True)
                gw = LLMGateway(
                    primary=OllamaProvider(model=model_name),
                    cache=cache,
                    mode=chosen_mode,
                    read_cache_in_live=True,
                )
                res_llm = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=gw)
                res_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=gw)
            model_comparison.append({
                "model": f"ollama/{model_name}",
                "status": "evaluated",
                "n": len(test_rows),
                "llm_only_item_f1": res_llm["item_f1"],
                "llm_only_exact": res_llm["exact_cart_match"],
                "cascade_item_f1": res_cas["item_f1"],
                "cascade_exact": res_cas["exact_cart_match"],
                "llm_call_pct": res_cas["llm_call_pct"],
                "schema_fail_pct": res_llm["schema_fail_pct"],
                "fallback_pct": res_llm["fallback_pct"],
                "p50_ms": res_cas["p50_ms"],
                "p95_ms": res_cas["p95_ms"],
                "cost_per_1k": res_cas["est_cost_per_1k"],
            })
        else:
            model_comparison.append({
                "model": f"ollama/{model_name}",
                "status": "not pulled locally",
                "n": len(test_rows),
            })

    # Honest deterministic baseline row
    off_gw = LLMGateway(cache=cache, mode="off")
    off_det = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=off_gw)
    off_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=off_gw)
    model_comparison.append({
        "model": "Deterministic Tier2 / Cascade (LLM_MODE=off)",
        "status": "evaluated",
        "n": len(test_rows),
        "llm_only_item_f1": off_det["item_f1"],
        "llm_only_exact": off_det["exact_cart_match"],
        "cascade_item_f1": off_cas["item_f1"],
        "cascade_exact": off_cas["exact_cart_match"],
        "llm_call_pct": 0.0,
        "schema_fail_pct": 0.0,
        "fallback_pct": off_cas["fallback_pct"],
        "p50_ms": off_cas["p50_ms"],
        "p95_ms": off_cas["p95_ms"],
        "cost_per_1k": 0.0,
    })

    if config.GEMINI_API_KEY and chosen_mode != "off":
        gem_gw = LLMGateway(primary=GeminiProvider(), cache=cache, mode=chosen_mode)
        gem_llm = evaluate_split(test_rows, products, customers, mode="llm_only", threshold=best_thresh, gateway=gem_gw)
        gem_cas = evaluate_split(test_rows, products, customers, mode="cascade", threshold=best_thresh, gateway=gem_gw)
        model_comparison.append({
            "model": f"gemini/{config.GEMINI_MODEL}",
            "status": "evaluated",
            "n": len(test_rows),
            "llm_only_item_f1": gem_llm["item_f1"],
            "llm_only_exact": gem_llm["exact_cart_match"],
            "cascade_item_f1": gem_cas["item_f1"],
            "cascade_exact": gem_cas["exact_cart_match"],
            "llm_call_pct": gem_cas["llm_call_pct"],
            "schema_fail_pct": gem_llm["schema_fail_pct"],
            "fallback_pct": gem_llm["fallback_pct"],
            "p50_ms": gem_cas["p50_ms"],
            "p95_ms": gem_cas["p95_ms"],
            "cost_per_1k": gem_cas["est_cost_per_1k"],
        })
    else:
        model_comparison.append({
            "model": f"gemini/{config.GEMINI_MODEL}",
            "status": "skipped (GEMINI_API_KEY not set)",
            "n": len(test_rows),
        })

    results_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "llm_mode": chosen_mode,
        "primary_model": primary_model if chosen_mode != "off" else "none (LLM_MODE=off)",
        "installed_ollama_models": installed_models,
        "dev_rows": len(dev_rows),
        "test_rows": len(test_rows),
        "human_rows": len(human_rows),
        "tuned_threshold": best_thresh,
        "dev_curve": dev_curve,
        "templated_ablation": templated_ablation,
        "human_ablation": human_ablation,
        "human_failures": human_failures,
        "cold_vs_warm": cold_warm_rows,
        "model_comparison": model_comparison,
    }
    (results_dir / "voice_eval.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Save dev precision/coverage curve
    curve_lines = [
        "# Voice Cascade Precision / Coverage Curve (Dev Split, n=60)",
        "",
        f"Selected threshold on dev: **{best_thresh}** | Mode: `{chosen_mode}`",
        "",
        "| Threshold | Tier1 Coverage % | Tier1 Precision | Cascade Item F1 | Cascade Exact Cart | Escalated % | LLM Call % |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in dev_curve:
        curve_lines.append(
            f"| {c['threshold']:.2f} | {c['tier1_coverage_pct']:.1f}% | {c['tier1_precision']:.3f} | "
            f"{c['cascade_item_f1']:.3f} | {c['cascade_exact_cart']:.3f} | {c['escalated_pct']:.1f}% | {c['llm_call_pct']:.1f}% |"
        )
    (results_dir / "voice_dev_curve.md").write_text("\n".join(curve_lines) + "\n", encoding="utf-8")

    md_lines = [
        "# Kirana OS v2 Eval Report (Phase 2.5 Honest Voice Eval)",
        "",
        "- **Templated Dataset:** `voice_gold.jsonl` (n=100: 60 dev, 40 held-out test, seed=42)",
        f"- **Externally Authored (Claude) Held-Out Dataset:** `voice_gold_human.jsonl` (n={len(human_rows)})",
        f"- **LLM Mode:** `{chosen_mode}` | **Active Model:** `{summary['primary_model']}`",
        f"- **Tuned Threshold (dev n={len(dev_rows)} only):** `{best_thresh}`",
        "",
    ]
    md_lines.extend(_render_ablation_section("Templated Held-Out Test Set", len(test_rows), templated_ablation))

    if human_rows:
        md_lines.extend(_render_ablation_section("Externally Authored (Claude) Held-Out Set", len(human_rows), human_ablation))
    else:
        md_lines.extend([
            "## Externally Authored (Claude) Held-Out Set (n=0)",
            "",
            "> `backend/evals/voice_gold_human.jsonl` not supplied yet. Add ~30 externally authored messy utterances and re-run `make eval-voice` (no tuning is performed on this set).",
            "",
        ])

    if cold_warm_rows:
        md_lines.extend([
            "## Cold vs Warm Model Latency (Ollama keep_alive=10m)",
            "",
            "| Model | Cold Load + Inference (ms) | Warm Inference (ms) |",
            "|---|---:|---:|",
        ])
        for cw in cold_warm_rows:
            md_lines.append(f"| {cw['model']} | {cw['cold_ms']:.1f} | {cw['warm_ms']:.1f} |")
        md_lines.append("")

    md_lines.extend([
        f"## Model Comparison (Templated Test Split, n={len(test_rows)})",
        "",
        "| Model | Status | n | LLM-only / Det-T2 F1 | LLM-only / Det-T2 Exact | Cascade F1 | Cascade Exact | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in model_comparison:
        if row["status"] != "evaluated":
            md_lines.append(
                f"| {row['model']} | {row['status']} | {row['n']} | - | - | - | - | - | - | - | - | - | - |"
            )
        else:
            md_lines.append(
                f"| {row['model']} | {row['status']} | {row['n']} | {row['llm_only_item_f1']:.3f} | "
                f"{row['llm_only_exact']:.3f} | {row['cascade_item_f1']:.3f} | "
                f"{row['cascade_exact']:.3f} | {row['llm_call_pct']:.1f}% | "
                f"{row['schema_fail_pct']:.1f}% | {row['fallback_pct']:.1f}% | "
                f"{row['p50_ms']:.2f} | {row['p95_ms']:.2f} | ${row['cost_per_1k']:.4f} |"
            )

    md_lines.extend([
        "",
        "See `docs/eval_validity.md` for dataset circularity, small-n confidence bounds, and hardware latency caveats.",
    ])

    report = "\n".join(md_lines) + "\n"
    (results_dir / "latest.md").write_text(report, encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 2.5 voice parse evaluation.")
    parser.add_argument("--mode", default=None, choices=["live", "replay", "off"])
    parser.add_argument("--models", default="", help="Comma-separated model names to compare")
    args = parser.parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()] or None
    run_voice_eval(llm_mode=args.mode, target_models_override=models)
    print((RESULTS_DIR / "latest.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
