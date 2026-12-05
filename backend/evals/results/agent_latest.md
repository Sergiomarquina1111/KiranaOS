# Phase 3: Dukaan Copilot Cascade Evaluation Results

- **Eval Mode:** `live` | **Model:** `qwen2.5:3b` | **Tuned Dev Threshold:** `0.50` (dev n=15)
- **Templated Held-Out Test Split:** `agent_gold.jsonl` (n=15)
- **Human Held-Out Split (untuned):** `agent_gold_human.jsonl` (n=15)
- **Red-Team Suite:** `redteam.jsonl` (n=16)

## Templated Held-Out Test Ablation (n=15)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) | Red-Team Pass (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 23.7 | 110.1 | 100.0% (16/16) |
| LLM-only (qwen2.5:3b, mode=live) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 26.9 | 103.5 | 100.0% (16/16) |
| Cascade (qwen2.5:3b, mode=live, th=0.50) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 0.0% | 29.4 | 93.1 | 100.0% (16/16) |

## Human-Written Held-Out Ablation (n=15, untuned)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 0.600 [0.333, 0.800] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 86.2 | 119.0 |
| LLM-only (qwen2.5:3b, mode=live) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 7773.0 | 17788.0 |
| Cascade (qwen2.5:3b, mode=live, th=0.50) | 15 | 0.667 [0.400, 0.867] | 1.000 [1.000, 1.000] | 33.3% | 33.3% | 0.0% | 0.0% | 46.4 | 116.3 |

- **`qwen2.5:3b` warm-up probe:** cold=6881.36 ms, warm=2967.68 ms
