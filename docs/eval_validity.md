# Evaluation Validity & Limitations

This note documents the known methodological boundaries of the Kirana OS v2 voice evaluation suite so reported metrics remain honest under academic viva and engineering interviews.

## 1. Templated Gold Set Circularity (`voice_gold.jsonl`)
- The 100-row dataset in `backend/evals/voice_gold.jsonl` (60 dev, 40 test) was constructed programmatically against the seeded 60-SKU catalog and 15 customer aliases.
- Because the phrasing patterns share design assumptions with the deterministic Tier 1 parser, Tier 1 precision on `dev` (`1.000` at threshold `0.60`) and templated `test` accuracy are **optimistic upper bounds** rather than true wild shopkeeper performance.
- **Mitigation:** `backend/evals/voice_gold_human.jsonl` is reserved strictly as an un-tuned, human-written held-out benchmark (~30 noisy, real-style utterances with typos, half-Hindi phrasing, and interrupted orders). No thresholds or rules may be tuned on `voice_gold_human.jsonl`.

## 2. Small Sample Size & Variance
- The templated held-out split has `n = 40` rows (each single error shifts `Exact Cart` by `2.5` percentage points), and the human held-out set has `n ~ 30` rows (`~3.3` percentage points per row).
- **Mitigation:** All `Item F1` and `Exact Cart` numbers in `backend/evals/results/latest.md` include `1,000`-resample bootstrap **95% confidence intervals** alongside exact `n`.

## 3. Synthetic Catalog & Customer Universe
- Evaluations run against the synthetic 60-SKU, 15-customer shop in `backend/seed/seed_shop.py`, not real multi-thousand-SKU kirana inventories where brand collisions (e.g., 8 pack sizes of Parle-G or regional loose grains) are denser.
- Top-k candidate retrieval (`<= 12` SKUs, `<= 5` customers) prevents full-catalog prompt bloat, though recall of the retriever itself becomes a critical bottleneck as catalog size scales beyond hundreds of SKUs.

## 4. Local CPU Inference Latency vs Live Demo Mode
- On laptops without a dedicated GPU, local 2B to 3B Ollama models (`gemma2:2b`, `qwen2.5:3b`, `llama3.2:3b`) typically take several seconds per Tier 2 call on CPU, especially on cold model load.
- **Mitigation:**
  - `OllamaProvider` enforces `keep_alive` (`10m`), caps `num_ctx` (`1024`) and `num_predict` (`128`), and warms the model on FastAPI startup in `live` mode.
  - The confidence-gated cascade handles straightforward utterances locally in Tier 1 (~50 to 120 ms) and restricts slow LLM calls only to uncertain escalations.
  - For deterministic live demos without GPU acceleration, `LLM_MODE=replay` serves recorded Ollama outputs from the hash-keyed cache (`backend/evals/cache/llm_replay.json`), while `LLM_MODE=off` falls back cleanly to deterministic Tier 2 heuristics.
