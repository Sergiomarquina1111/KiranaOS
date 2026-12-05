# Kirana OS v2 Eval Report (Phase 2 Voice Cascade)

- **Dataset:** `voice_gold.jsonl` (100 rows: 60 dev, 40 held-out test, seed=42)
- **LLM Mode:** `off` | **Primary Model:** `qwen2.5:3b`
- **Tuned Threshold (on dev only):** `0.6`

## Test Set Ablation (n=40 held-out)

| Strategy | Item F1 | Qty Acc | Payment Acc | Customer Acc | Exact Cart | Escalated % | LLM Call % | p50 (ms) | p95 (ms) | Est Cost / 1k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tier1-only | 0.933 | 0.900 | 1.000 | 1.000 | 0.875 | 0.0% | 0.0% | 92.72 | 143.70 | $0.0000 |
| LLM-only | 0.962 | 0.950 | 1.000 | 1.000 | 0.900 | 100.0% | 0.0% | 428.11 | 564.27 | $0.0000 |
| Cascade | 0.995 | 0.975 | 1.000 | 1.000 | 0.950 | 15.0% | 0.0% | 111.81 | 512.89 | $0.0000 |

## Model Comparison (Test Split, n=40)

| Model | Status | LLM-only Item F1 | LLM-only Exact | Cascade Item F1 | Cascade Exact | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ollama/qwen2.5:3b | not pulled locally | - | - | - | - | - | - | - |
| ollama/qwen2.5:7b | not pulled locally | - | - | - | - | - | - | - |
| ollama/llama3.2:3b | not pulled locally | - | - | - | - | - | - | - |
| deterministic-fallback (LLM_MODE=off) | evaluated | 0.962 | 0.900 | 0.995 | 0.950 | 110.28 | 505.89 | $0.0000 |
| gemini/gemini-2.5-flash | skipped (GEMINI_API_KEY not set) | - | - | - | - | - | - | - |
