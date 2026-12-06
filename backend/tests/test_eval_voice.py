import json

from evals.eval_voice import bootstrap_ci, run_voice_eval


def test_bootstrap_ci_bounds_around_mean():
    vals = [1.0, 1.0, 0.0, 1.0, 0.5, 1.0, 0.8, 1.0]
    mean, lo, hi = bootstrap_ci(vals, n_boot=500, seed=42)
    assert 0.0 <= lo <= mean <= hi <= 1.0
    assert bootstrap_ci(vals, n_boot=500, seed=42) == (mean, lo, hi)


def test_eval_voice_honest_labels_and_human_gold_table(tmp_path):
    gold_path = tmp_path / "mini_gold.jsonl"
    mini_gold = [
        {"id": "d1", "split": "dev", "category": "clean", "utterance": "2 Parle-G, 1 Maggi", "items": [{"sku": "parle-g-200g", "qty": 2}, {"sku": "maggi-70g", "qty": 1}], "payment": "cash", "customer_id": None},
        {"id": "d2", "split": "dev", "category": "ambiguous", "utterance": "bhai woh chhota surf aur namak, Gupta aunty ko likh dena", "items": [{"sku": "surf-excel-500g", "qty": 1}, {"sku": "tata-salt-1kg", "qty": 1}], "payment": "udhaar", "customer_id": "gupta-aunty"},
        {"id": "t1", "split": "test", "category": "clean", "utterance": "1 Tata Salt and 2 Surf Excel", "items": [{"sku": "tata-salt-1kg", "qty": 1}, {"sku": "surf-excel-500g", "qty": 2}], "payment": "cash", "customer_id": None},
        {"id": "t2", "split": "test", "category": "udhaar_upi", "utterance": "paanch Parle-G, ek Maggi, Sharma ji ke udhaar me likh do", "items": [{"sku": "parle-g-200g", "qty": 5}, {"sku": "maggi-70g", "qty": 1}], "payment": "udhaar", "customer_id": "sharma-family"},
    ]
    gold_path.write_text("\n".join(json.dumps(r) for r in mini_gold) + "\n", encoding="utf-8")

    human_path = tmp_path / "voice_gold_human.jsonl"
    human_rows = [
        {
            "id": "h1",
            "utterance": "bhai 2 parle g aur ek maggi dena",
            "items": [{"sku": "parle-g-200g", "qty": 2}, {"sku": "maggi-70g", "qty": 1}],
            "payment": "cash",
            "customer_id": None,
        },
        {
            "id": "h2",
            "utterance": "tata namak 1 aur surf excel 1 sharma ji ko likh do",
            "items": [{"sku": "tata-salt-1kg", "qty": 1}, {"sku": "surf-excel-500g", "qty": 1}],
            "payment": "udhaar",
            "customer_id": "sharma-family",
        },
    ]
    human_path.write_text("\n".join(json.dumps(r) for r in human_rows) + "\n", encoding="utf-8")

    results_dir = tmp_path / "results"
    summary = run_voice_eval(
        llm_mode="off",
        gold_path=gold_path,
        human_gold_path=human_path,
        results_dir=results_dir,
        cache_path=tmp_path / "cache.json",
    )

    assert summary["human_rows"] == 2
    assert "Deterministic Tier2 (LLM off)" in summary["templated_ablation"]
    assert "Cascade (LLM off)" in summary["templated_ablation"]
    assert "LLM-only" not in summary["templated_ablation"]

    md = (results_dir / "latest.md").read_text(encoding="utf-8")
    assert "## Templated Held-Out Test Set (n=2)" in md
    assert "## Externally Authored (Claude) Held-Out Set (n=2)" in md
    assert "95% CI" in md
    assert "Deterministic Tier2 (LLM off)" in md
