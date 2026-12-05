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
