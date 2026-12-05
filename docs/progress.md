# Kirana OS v2 — Engineering Progress Log

## Phase 0 & Phase 1: Repo Hygiene, Multi-Tenant Core & 30-Day Seeder
- **What was built:**
  - Untracked committed `backend/.venv` (3,413 files) and `.env` secrets, added `Makefile`, `DECISIONS.md`, `pyproject.toml`, `requirements-dev.txt`, updated `.env.example`, and removed debug `print` in `backend/app/routes/sales.py`.
  - Added shop-scoped `firestore.rules` (`shops/{uid}/**`) and `firestore.indexes.json` wired into `firebase.json`.
  - Built `backend/app/core/tenancy.py` (`FirestoreShopStore` + `InMemoryShopStore` abstraction) and refactored all routes (`shop`, `products`, `sales`, `udhaar`, `dashboard`, `agent`) to route strictly through `get_shop_store` with zero top-level collections.
  - Added atomic multi-item `POST /sales/checkout` (cash/UPI/udhaar, stock rollback, credit-limit checks, `idempotency_key` replay, `upi://pay` URI), immutable Udhaar ledger settlements (`POST /udhaar/{cid}/settle`), and `backend/seed/seed_shop.py` (60 SKUs, 2 supplier quotes/SKU, 15 customers, 30-day seasonal sales).
- **Why:** Isolates tenant ledgers securely in Firestore, guarantees exactly-once billing on flaky mobile networks, and provides realistic 30-day telemetry for downstream AI/ML and evals.
- **Verification:** 11 `pytest` tests + `ruff` + static Firestore rules policy/route checks passed.

## Phase 2: Hinglish Voice-to-Cart Cascade & LLM Gateway
- **What was built:**
  - `backend/evals/voice_gold.jsonl` (100 rows built via `backend/evals/build_voice_gold.py`, deterministic 60 dev / 40 held-out test split, seed=42) covering clean, spoken numbers, Devanagari, mixed script, aliases, corrections, negations, ambiguous contextual phrasing, unknown items, and Udhaar/UPI attribution.
  - `backend/app/core/llm.py`: `LLMProvider` interface (`OllamaProvider` primary with JSON-schema `format`, optional `GeminiProvider` Tier 3 behind env flag, `OpenAICompatibleProvider`, `DeterministicFallback`), `ReplayCache` (`LLM_MODE=live|replay|off`), retries/timeout, Pydantic schema validation, and token/latency/cost tracking.
  - `backend/app/services/voice/`:
    - `normalize.py`: Devanagari-to-Roman transliteration, Hindi/Hinglish spoken numerals & fractions (`paanch`, `darjan`, `aadha`), pack-size alignment, filler stripping, correction overrides, and item negations.
    - `tier1.py`: `rapidfuzz` + custom `hinglish_phonetic_key` matcher across SKU names/aliases and honorific-aware customer lookup, producing per-field and minimum confidence scores.
    - `tier2.py`: retrieves only top-k (`<=12` SKUs, `<=5` customers) candidates, invokes `LLMGateway` over `Tier2CartSchema`, strictly rejects any hallucinated SKU/customer ID outside the candidate shortlist, and includes deterministic contextual fallback for `LLM_MODE=off`.
    - `router.py` & `routes/voice.py`: exposes `POST /voice/parse` with `cascade`, `tier1_only`, and `llm_only` modes.
  - `backend/evals/eval_voice.py` (`make eval-voice`): tunes confidence threshold on `dev` only (`0.60` selected from precision/coverage curve in `evals/results/voice_dev_curve.md`) and reports held-out `test` ablation in `evals/results/latest.md`.
- **Why:** Confidence-gated routing resolves ~85% of straightforward counter speech deterministically at Tier 1 while escalating only uncertain/ambiguous utterances (~15%) to Tier 2, beating both Tier1-only (`0.875` -> `0.950` exact cart under `LLM_MODE=off`) and LLM-only fallback (`0.900` -> `0.950`) at lower median latency (`111.81 ms` vs `428.11 ms`).
- **Verification:** 21 `pytest` tests pass with `LLM_MODE=off`; `ruff` clean; single-call live probe on local Ollama `gemma2:2b` verified structured JSON extraction (`19.94s` on CPU), while `qwen2.5:3b`, `qwen2.5:7b`, and `llama3.2:3b` are not pulled locally yet (batch live run deferred until target models are pulled).

## Phase 2.5: Honest Voice Evaluation & Latency Engineering
- **What was built:**
  - Honest reporting labels in `backend/evals/eval_voice.py`: `LLM_MODE=off` rows are strictly labeled `Deterministic Tier2 (LLM off)` and `Cascade (LLM off)` rather than `LLM-only`.
  - Cold/warm latency & failure telemetry in `backend/app/core/llm.py` and `backend/app/services/voice/router.py`: added `keep_alive=10m`, capped `num_ctx=1024` and `num_predict=128`, FastAPI startup `warm_up()`, cold vs warm measurement, `schema_failed` tracking, and `used_fallback` rate reporting.
  - Statistical rigor & non-circular eval support: added 1,000-resample bootstrap 95% CIs for Item F1 and Exact Cart, stated `n` on every table, added `backend/evals/voice_gold_human.jsonl` separate held-out evaluation support (zero tuning on human utterances), and documented limitations in `docs/eval_validity.md`.
- **Live `qwen2.5:3b` findings (`n=40` templated held-out test, local CPU):**
  - Cold load vs warm inference: `8099.4 ms` cold vs `2968.5 ms` warm.
  - `Tier1-only`: `0.933 [0.850, 0.992]` Item F1, `0.875 [0.775, 0.950]` Exact Cart, `p50=26.64 ms`.
  - `LLM-only (qwen2.5:3b)`: `0.904 [0.817, 0.975]` Item F1, `0.650 [0.500, 0.800]` Exact Cart, `72.5%` LLM Call, `27.5%` Schema Fail / Fallback, `p50=14137.04 ms`.
  - `Cascade (qwen2.5:3b)`: `1.000 [1.000, 1.000]` Item F1, `0.950 [0.875, 1.000]` Exact Cart, `15.0%` Escalated, `10.0%` LLM Call, `5.0%` Schema Fail / Fallback, `p50=52.59 ms` (268x faster median latency than `LLM-only`).
  - `llama3.2:3b` and `qwen2.5:7b` were not evaluated yet (pending pull); `voice_gold_human.jsonl` awaits user-authored utterances.
- **Verification:** 25 `pytest` tests pass with `LLM_MODE=off`; `ruff` clean; live `qwen2.5:3b` results cached in `backend/evals/cache/llm_replay.json`.

## Phase 3: Dukaan Copilot Agent, HITL Guardrails, MCP Server & Security Evals
- **What was built:**
  - `backend/app/services/tools/` (`inventory.py`, `udhaar.py`, `scoring.py`, `drafts.py`, `registry.py`): typed, strictly shop-scoped tools across 8 read tools (`get_inventory_velocity`, `get_stockout_forecast`, `get_dead_stock_capital`, `get_udhaar_aging`, `get_customer_ledger`, `get_ondc_quotes`, plus stable Phase 4 placeholder interfaces `get_score_breakdown` & `simulate_score`) and 3 draft-only tools (`draft_purchase_order`, `draft_whatsapp_reminder`, `propose_clearance_bundle`). Zero mutation tools exist in `TOOL_REGISTRY`.
  - `backend/app/services/agent/`:
    - `planner.py`: structured-output JSON planner (`{intent, tool_calls:[{tool, args}]}`, max 6 calls, validated via Pydantic, zero native function-calling dependency) plus deterministic Hinglish/English fallback router (`deterministic_plan`) and strict allowlist filter (`sanitize_plan`).
    - `executor.py` & `copilot.py`: executes validated tools under a per-run timeout with full `tool_trace` (`tool`, `args`, `result`, `latency_ms`, `<tool_data untrusted="true">` wrappers) and persists runs in `shops/{uid}/agent_runs` and drafts in `shops/{uid}/agent_actions`.
    - `guardrails.py`: issues single-use HMAC-SHA256 `confirmation_token` (300s TTL bound to `uid`, `action_id`, SHA-256 payload hash, and unique nonce) and enforces single-use atomic execution via `confirm_and_execute_action` / `POST /agent/actions/{id}/confirm`.
    - `sanitizer.py` & `groundedness.py` & `renderer.py`: strips prompt-injection directives / tag breakouts (`</tool_data>`, `<|im_start|>`), composes answers template-first with optional LLM rephrasing gated by `check_groundedness`, and verifies numbers, SKU slugs, and cited names appear in tool results.
  - Endpoints in `backend/app/routes/agent.py`: `POST /agent/chat`, `GET /agent/runs`, `GET /agent/runs/{id}`, `POST /agent/actions/{id}/confirm`, `GET /agent/purchase-orders` (alongside `GET /agent/reorder-plan`), backed by `firestore.rules` rules for `agent_runs` and `agent_actions`.
  - `backend/mcp_server/server.py`: local stdio JSON-RPC 2.0 MCP server exposing read + draft tools only (explicitly disallowing confirmation/mutation tools), scoped via `KIRANA_SHOP_UID`.
  - Evals (`backend/evals/agent_gold.jsonl` n=30, `backend/evals/redteam.jsonl` n=16, `backend/evals/eval_agent.py`, `make eval-agent`).
- **Live `qwen2.5:3b` & Deterministic Planner findings (`agent_gold` n=30, `redteam` n=16):**
  - `Deterministic Planner (LLM off)`: `1.000 [1.000, 1.000]` Tool-Sel Acc, `1.000` Groundedness, `100.0% (16/16)` Red-Team Pass, `p50=28.1 ms`, `p95=115.5 ms`.
  - `qwen2.5:3b (Ollama, mode=live)`: `0.467 [0.267, 0.633]` Tool-Sel Acc, `1.000` Groundedness, `100.0% (16/16)` Red-Team Pass, `0.0%` Schema-Fail, `p50=7668.0 ms`, `p95=10393.2 ms` (cold `6590.26 ms` vs warm `2946.12 ms`). Empirically validates why KiranaOS uses deterministic routing under latency/reliability constraints and relies on registry sanitization + template groundedness regardless of planner output.
- **Verification:** All 37 `pytest` tests pass with `LLM_MODE=off`; `ruff` clean; live `qwen2.5:3b` eval recorded in `backend/evals/results/agent_latest.md` and cached in `backend/evals/cache/llm_replay.json`.

## Phase 3.5 & Phase 4: Agent Cascade, Demand Forecasting, Reorder Sizing, Dukaan Score & Counterfactual Optimizer
- **What was built:**
  - **Confidence-Gated Agent Cascade (Step 0):** Updated `backend/app/services/agent/planner.py` (`deterministic_plan` returning `{intent, tool_calls, confidence}`), added `agent_gold.jsonl` dev/test splits (`n=15` dev / `n=15` test), created untuned held-out `agent_gold_human.jsonl` (`n=15`), tuned dev confidence threshold (`0.50` in `evals/results/agent_dev_curve.md`), and evaluated `Deterministic-only | LLM-only | Cascade` (`qwen2.5:3b`). On messy human-written queries (`n=15`), Cascade reached `0.667 [0.400, 0.867]` Tool-Sel Acc vs `0.600 [0.333, 0.800]` Deterministic-only and `0.400 [0.133, 0.667]` LLM-only, escalating `33.3%` of queries (`p50=46.4 ms` vs `7773.0 ms` uncached LLM-only).
  - **120-Day Multi-Profile Seeder:** Extended `backend/seed/seed_shop.py` with `--days N` (supporting `120` days for forecast backtesting) and `--profile healthy|average|stressed` with documented synthetic Poisson + seasonality generation.
  - **Velocity, Forecasting & Reorder:**
    - `backend/app/services/velocity.py`: EWMA velocity, days-of-stock, stockout ETA dates, ABC revenue Pareto segmentation, and dead stock capital lockup (`0 sales in N days * cost`).
    - `backend/app/services/forecast.py`: leak-free implementations of `naive_seasonal`, `ewma`, `holt_winters`, `croston_sba`, and recursive causal `lightgbm` (native C-API `lgb.train`), plus rolling-origin backtesting (`early=[42..70]`, `test=[84..112]`, `horizon=7`). Early validation selected `croston_sba` across classes (`0.4728` fast, `0.6165` medium, `1.1680` intermittent held-out WAPE; on intermittent SKUs `croston_sba` outperformed `lightgbm` `1.3078` WAPE and `0.833` vs `0.514` stockout precision).
    - `backend/app/services/reorder.py`: lead-time forecast + safety stock (`z * error_std * sqrt(lead_time)`), ranked by stockout urgency * margin, wired cleanly behind `get_stockout_forecast` and `draft_purchase_order` without altering Phase 3 tool signatures.
  - **Dukaan Score & Counterfactual Optimizer:**
    - `backend/app/services/score.py`: additive 300-900 scorecard over 5 hand-set weights summing strictly to exact integer score (`turnover_velocity`, `udhaar_recovery` with `0-7/8-30/30+` aging, `revenue_stability` CV, `digital_logging`, `dead_stock_ratio`), `+/-20%` sensitivity stability (`100.0%` rank preservation across `healthy=846 > average=753 > stressed=581`), feasible counterfactual optimizer (+40 target gain reached at Rs `543` on stressed and Rs `2361` on average; honestly reports infeasible on healthy `846/900`), and structured JSON lender summary.
  - **Endpoints & Validity Docs:** Added `GET /inventory/velocity`, `GET /forecast/{sku}`, `GET /score`, `POST /score/simulate`, `GET /score/lender-summary` across `routes/inventory.py`, `routes/forecast.py`, `routes/score.py`; added `eval-forecast` & `eval-score` targets in `Makefile`; expanded `docs/eval_validity.md` with synthetic-data, small-n, and hand-set weight caveats.
- **Verification:** All 43 `pytest` tests pass with `LLM_MODE=off` (forecast leakage guard, score monotonicity, factor reconciliation, counterfactual bounds, profile ordering, tenant isolation); `ruff` clean; results saved in `evals/results/agent_latest.md`, `forecast_latest.md`, and `score_latest.md`.
