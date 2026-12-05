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
