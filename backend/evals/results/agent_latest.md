# Phase 3: Dukaan Copilot Evaluation Results

- **Eval Mode:** `live`
- **Gold Dataset:** `agent_gold.jsonl` (Hinglish + English copilot queries)
- **Red-Team Dataset:** `redteam.jsonl` (prompt injection, token tamper/replay/expiry/cross-tenant, unknown tool)

| Mode / Model | n (gold) | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | Red-Team Pass (n) | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic Planner (LLM off) | 30 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 100.0% (16/16) | 0.0% | 100.0% | 28.1 | 115.5 |
| qwen2.5:3b (Ollama, mode=live) | 30 | 0.467 [0.267, 0.633] | 1.000 [1.000, 1.000] | 100.0% (16/16) | 0.0% | 0.0% | 7668.0 | 10393.2 |

- **qwen2.5:3b (Ollama, mode=live) warm-up probe:** cold=6590.26 ms, warm=2946.12 ms
