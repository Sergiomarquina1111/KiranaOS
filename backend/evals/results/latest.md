# Kirana OS v2 Eval Report (Phase 2.5 Honest Voice Eval)

- **Templated Dataset:** `voice_gold.jsonl` (n=100: 60 dev, 40 held-out test, seed=42)
- **Human Held-Out Dataset:** `voice_gold_human.jsonl` (n=0)
- **LLM Mode:** `live` | **Active Model:** `qwen2.5:3b`
- **Tuned Threshold (dev n=60 only):** `0.6`

## Templated Held-Out Test Set (n=40)

| Strategy | n | Item F1 (95% CI) | Qty Acc | Payment Acc | Customer Acc | Exact Cart (95% CI) | Escalated % | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Tier1-only | 40 | 0.933 [0.850, 0.992] | 0.900 | 1.000 | 1.000 | 0.875 [0.775, 0.950] | 0.0% | 0.0% | 0.0% | 0.0% | 26.64 | 42.47 | $0.0000 |
| LLM-only (qwen2.5:3b) | 40 | 0.904 [0.817, 0.975] | 0.825 | 0.875 | 0.900 | 0.650 [0.500, 0.800] | 100.0% | 72.5% | 27.5% | 27.5% | 14137.04 | 31365.39 | $0.0000 |
| Cascade (qwen2.5:3b) | 40 | 1.000 [1.000, 1.000] | 0.975 | 0.975 | 0.975 | 0.950 [0.875, 1.000] | 15.0% | 10.0% | 5.0% | 5.0% | 52.59 | 14976.89 | $0.0000 |

## Human-Written Held-Out Set (n=0)

> `backend/evals/voice_gold_human.jsonl` not supplied yet. Add ~30 hand-written messy utterances and re-run `make eval-voice` (no tuning is performed on this set).

## Cold vs Warm Model Latency (Ollama keep_alive=10m)

| Model | Cold Load + Inference (ms) | Warm Inference (ms) |
|---|---:|---:|
| qwen2.5:3b | 8099.4 | 2968.5 |

## Model Comparison (Templated Test Split, n=40)

| Model | Status | n | LLM-only / Det-T2 F1 | LLM-only / Det-T2 Exact | Cascade F1 | Cascade Exact | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ollama/qwen2.5:3b | evaluated | 40 | 0.904 | 0.650 | 1.000 | 0.950 | 10.0% | 27.5% | 27.5% | 52.59 | 14976.89 | $0.0000 |
| Deterministic Tier2 / Cascade (LLM_MODE=off) | evaluated | 40 | 0.962 | 0.900 | 0.995 | 0.950 | 0.0% | 0.0% | 15.0% | 47.43 | 191.86 | $0.0000 |
| gemini/gemini-2.5-flash | skipped (GEMINI_API_KEY not set) | 40 | - | - | - | - | - | - | - | - | - | - |

See `docs/eval_validity.md` for dataset circularity, small-n confidence bounds, and hardware latency caveats.
