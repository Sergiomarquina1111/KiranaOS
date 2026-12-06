# Phase 3: Dukaan Copilot Cascade Evaluation Results

- **Eval Mode:** `live` | **Model:** `qwen2.5:3b` | **Tuned Dev Threshold:** `0.50` (dev n=15)
- **Templated Held-Out Test Split:** `agent_gold.jsonl` (n=15)
- **Externally Authored (Claude) Held-Out Split (untuned):** `agent_gold_human.jsonl` (n=25)
- **Red-Team Suite:** `redteam.jsonl` (n=16)

## Templated Held-Out Test Ablation (n=15)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) | Red-Team Pass (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 76.1 | 868.3 | 100.0% (16/16) |
| LLM-only (qwen2.5:3b, mode=live) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 83.7 | 212.9 | 100.0% (16/16) |
| Cascade (qwen2.5:3b, mode=live, th=0.50) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 0.0% | 36.5 | 467.9 | 100.0% (16/16) |

## Externally Authored (Claude) Held-Out Ablation (n=25, untuned)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 25 | 0.720 [0.520, 0.880] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 171.1 | 2068.5 |
| LLM-only (qwen2.5:3b, mode=live) | 25 | 0.600 [0.400, 0.760] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 7448.2 | 13707.2 |
| Cascade (qwen2.5:3b, mode=live, th=0.50) | 25 | 0.720 [0.520, 0.880] | 1.000 [1.000, 1.000] | 28.0% | 28.0% | 0.0% | 0.0% | 72.3 | 946.0 |

- **`qwen2.5:3b` warm-up probe:** cold=8163.09 ms, warm=3886.92 ms
