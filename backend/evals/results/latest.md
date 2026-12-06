# Kirana OS v2 Eval Report (Phase 2.5 Honest Voice Eval)

- **Templated Dataset:** `voice_gold.jsonl` (n=100: 60 dev, 40 held-out test, seed=42)
- **Externally Authored (Claude) Held-Out Dataset:** `voice_gold_human.jsonl` (n=30)
- **LLM Mode:** `live` | **Active Model:** `qwen2.5:3b`
- **Tuned Threshold (dev n=60 only):** `0.6`

## Templated Held-Out Test Set (n=40)

| Strategy | n | Item F1 (95% CI) | Qty Acc | Payment Acc | Customer Acc | Exact Cart (95% CI) | Escalated % | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Tier1-only | 40 | 0.933 [0.850, 0.992] | 0.900 | 1.000 | 1.000 | 0.875 [0.775, 0.950] | 0.0% | 0.0% | 0.0% | 0.0% | 85.83 | 126.26 | $0.0000 |
| LLM-only (qwen2.5:3b) | 40 | 0.904 [0.817, 0.975] | 0.825 | 0.875 | 0.900 | 0.650 [0.500, 0.800] | 100.0% | 72.5% | 27.5% | 27.5% | 13666.65 | 53019.39 | $0.0000 |
| Cascade (qwen2.5:3b) | 40 | 1.000 [1.000, 1.000] | 0.975 | 0.975 | 0.975 | 0.950 [0.875, 1.000] | 15.0% | 10.0% | 5.0% | 5.0% | 92.39 | 17175.05 | $0.0000 |

## Externally Authored (Claude) Held-Out Set (n=30)

| Strategy | n | Item F1 (95% CI) | Qty Acc | Payment Acc | Customer Acc | Exact Cart (95% CI) | Escalated % | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Tier1-only | 30 | 0.878 [0.767, 0.978] | 0.850 | 0.900 | 0.933 | 0.733 [0.567, 0.867] | 0.0% | 0.0% | 0.0% | 0.0% | 115.79 | 229.07 | $0.0000 |
| LLM-only (qwen2.5:3b) | 30 | 0.944 [0.867, 1.000] | 0.817 | 0.833 | 0.900 | 0.667 [0.500, 0.833] | 100.0% | 73.3% | 26.7% | 26.7% | 18795.90 | 52926.85 | $0.0000 |
| Cascade (qwen2.5:3b) | 30 | 0.878 [0.767, 0.978] | 0.850 | 0.900 | 0.933 | 0.733 [0.567, 0.867] | 3.3% | 0.0% | 3.3% | 3.3% | 77.67 | 156.05 | $0.0000 |

## Cold vs Warm Model Latency (Ollama keep_alive=10m)

| Model | Cold Load + Inference (ms) | Warm Inference (ms) |
|---|---:|---:|
| qwen2.5:3b | 9497.7 | 3839.6 |

## Model Comparison (Templated Test Split, n=40)

| Model | Status | n | LLM-only / Det-T2 F1 | LLM-only / Det-T2 Exact | Cascade F1 | Cascade Exact | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ollama/qwen2.5:3b | evaluated | 40 | 0.904 | 0.650 | 1.000 | 0.950 | 10.0% | 27.5% | 27.5% | 92.39 | 17175.05 | $0.0000 |
| Deterministic Tier2 / Cascade (LLM_MODE=off) | evaluated | 40 | 0.962 | 0.900 | 0.995 | 0.950 | 0.0% | 0.0% | 15.0% | 108.67 | 511.55 | $0.0000 |
| gemini/gemini-2.5-flash | skipped (GEMINI_API_KEY not set) | 40 | - | - | - | - | - | - | - | - | - | - |

See `docs/eval_validity.md` for dataset circularity, small-n confidence bounds, and hardware latency caveats.
