# Phase 3: Dukaan Copilot Cascade Evaluation Results

- **Eval Mode:** `replay` | **Model:** `qwen2.5:3b` | **Tuned Dev Threshold:** `0.50` (dev n=15)
- **Templated Held-Out Test Split:** `agent_gold.jsonl` (n=15)
- **Agent-Authored Held-Out Split (untuned):** `agent_gold_human.jsonl` (n=15)
- **Red-Team Suite:** `redteam.jsonl` (n=16)

## Templated Held-Out Test Ablation (n=15)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) | Red-Team Pass (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 17.7 | 192.5 | 100.0% (16/16) |
| LLM-only (qwen2.5:3b, mode=replay) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 12.9 | 51.1 | 100.0% (16/16) |
| Cascade (qwen2.5:3b, mode=replay, th=0.50) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 0.0% | 17.2 | 184.0 | 100.0% (16/16) |

## Agent-Authored Held-Out Ablation (n=15, untuned)

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 0.600 [0.333, 0.800] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 39.5 | 184.8 |
| LLM-only (qwen2.5:3b, mode=replay) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 10.3 | 73.5 |
| Cascade (qwen2.5:3b, mode=replay, th=0.50) | 15 | 0.667 [0.400, 0.867] | 1.000 [1.000, 1.000] | 33.3% | 33.3% | 0.0% | 0.0% | 36.8 | 196.1 |

