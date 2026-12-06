# Kirana OS v2

A voice-first counter POS, Udhaar ledger, AI Dukaan Copilot, inventory intelligence, and explainable MSME credit-readiness assistant built for Indian Kirana shopkeepers (**Flutter + FastAPI + Firebase/In-Memory + Local Ollama**).

---

## 1. Problem & Target Users

Neighborhood Kirana owners process fast Hinglish/Hindi counter transactions (`"do parle-g aur aadha kilo aata ravi ji ke khate mein likho"`), manage informal customer credit (Udhaar) without systematic aging reminders, hold dead working capital in slow-moving stock, and lack formal cash-flow documentation for affordable short-term working capital.

Kirana OS v2 pairs a ledger-styled Flutter mobile app with a multi-tenant FastAPI backend designed to stay **fast on low-resource hardware**, **safe against LLM errors and prompt injection**, and **honest about synthetic vs real-world evidence**.

---

## 2. System Architecture

```mermaid
flowchart LR
    UI["Flutter App (Riverpod + Material UI)"] -->|"Bearer JWT or DEMO X-Dev-Uid"| API["FastAPI Gateway & Auth (app/main.py)"]
    API -->|"Uid-scoped tenancy"| STORE["ShopStore (Firestore shops/uid or InMemory)"]

    API -->|"/voice/parse"| VC["Voice Cascade: Normalize + RapidFuzz/Phonetic -> Conf >= 0.60"]
    VC -->|"Escalated (15% dev/test; 3.3% ext)"| LLMV["Ollama qwen2.5:3b / Replay / Det. Fallback"]

    API -->|"/agent/chat"| AC["Copilot Cascade: Det. Planner -> Conf >= 0.50"]
    AC -->|"Escalated (0% test; 28% ext)"| LLMA["Ollama qwen2.5:3b (Sanitized & Grounded)"]
    AC --> TOOLS["Read & Draft-Only Tools (PO, WhatsApp, Bundle)"]
    TOOLS -->|"HMAC-SHA256 Token (300s TTL, single-use nonce)"| CONFIRM["Human Tap -> /agent/actions/{id}/confirm"]

    API -->|"/inventory, /forecast, /score"| ML["Velocity + Asymmetric Forecast (EWMA/LightGBM/Croston) + 300-900 Dukaan Score"]
    ML --> STORE
    CONFIRM --> STORE
```

---

## 3. Screens & Core Capabilities (`lib/screens/`)

| Screen | File | Implemented Capabilities |
| --- | --- | --- |
| **Splash & Auth** | `splash_screen.dart`, `login_screen.dart` | Demo-mode bypass (`DEMO=true`) or Firebase Auth gate |
| **Home Dashboard** | `home_screen.dart` | Live revenue/Udhaar/dead-stock KPIs, top stockout risks, Dukaan Score summary, one-tap Daily Brief, navigation to Inventory & Sourcing |
| **Counter POS & Barcode** | `pos_checkout_screen.dart`, `scan_sale_screen.dart` | Multi-item cart, Cash/UPI (`upi://pay` URI)/Udhaar checkout with client-generated UUID v4 `idempotency_key` |
| **Hinglish Voice Capture** | `voice_capture_screen.dart` | `speech_to_text` (`hi-IN`/`en-IN`), Tier/confidence pill, editable parsed item qty/mode chips, one-tap atomic checkout |
| **Udhaar Khata** | `udhaar_screen.dart`, `udhaar_customer_detail_screen.dart` | Aging bucket filters (`0-7d`, `8-30d`, `30+d`), partial/full atomic settlements, agent-drafted editable WhatsApp reminder via `url_launcher` |
| **Inventory Intelligence** | `inventory_screen.dart` | SKU search, velocity tier filters, EWMA velocity / Cover Days / Stockout ETA chips, ABC badges, dead-stock banner, `Add SKU` form, inline `Restock PO` draft |
| **Sourcing (ONDC)** | `sourcing_screen.dart` | Ranked urgency x margin reorder list, per-SKU distributor vs ONDC quote spread, PO drafts list with HMAC `confirmation_token` confirm flow, confirmed POs |
| **Dukaan Copilot** | `copilot_chat_screen.dart` | Groundedness badge, reasoning trace drawer (`tool_trace`), action cards requiring explicit user tap + confirmation token |
| **Dukaan Score & Loans** | `lending_screen.dart` | Additive 300-900 credit-readiness gauge, 5 reason-coded factor bars, `+20/+40/+60` counterfactual action plan simulator, lender JSON summary |

---

## 4. Quick Setup (6 Commands)

*(Windows note: if `make` is not installed, activate `backend\.venv\Scripts\activate` and run `python -m scripts.run_demo` in step 3; pass `PORT=8001` if port `8000` is busy.)*

```bash
# 1. Install backend dependencies into backend/.venv
make setup

# 2. Pull local 3B Ollama model (optional; skip when running with LLM_MODE=off or make demo replay cache)
ollama pull qwen2.5:3b

# 3. Start backend demo server (seeds 30d healthy shop, AUTH_MODE=dev, LLM_MODE=replay, binds 0.0.0.0:8000)
make demo

# 4. Install Flutter dependencies
flutter pub get

# 5. Launch app (use 10.0.2.2 on Android Emulator, or your PC's LAN IPv4 from ipconfig on a real phone)
flutter run --dart-define=DEMO=true --dart-define=API_BASE_URL=http://10.0.2.2:8000

# 6. Run test suites & lint
cd backend && pytest -v --cov=app && ruff check app tests seed evals mcp_server scripts && cd .. && flutter analyze && flutter test
```

---

## 5. Inventory Policy & Forecasting Key Finding

We evaluated 120 simulated days across `n=20` paired seeds (`healthy`, `average`, `stressed`) comparing a swept baseline (`m * reorder_level`, `m in [0.6..2.5]`) against our forecast + safety-stock policy (`z in [0.50..2.00]`, using `3:1` asymmetric-selected models: `fast=ewma`, `medium=lightgbm`, `intermittent=croston_sba`).

![Matched-Inventory Tradeoff Frontier](backend/evals/results/policy_tradeoff.png)

- **Main Finding:** Forecast + safety stock achieves an **equivalent lost-sales vs working-capital frontier** to a well-tuned baseline `reorder_level`. Scaled baseline equals or beats the forecast policy at lower buffer levels (`z <= 1.28` on `average` and `z <= 1.00` on `healthy`), while Forecast + safety edges ahead only in the high-availability tail (`z >= 1.65` on `average`: `Rs 2,802` vs `Rs 3,634` interpolated lost sales at matched `Rs 31,813` inventory held).
- **Stressed Shop Caveat:** Against the unscaled `1.0x` seeder `reorder_level`, the baseline logs a lower stockout rate (`0.41%` vs `0.59%`) simply because its fixed thresholds tie up extra inventory (`Rs 25,386` vs `Rs 23,999`) relative to `0.65x` stressed demand.
- **Defensible Benefit & Hypothesis:** Rather than claiming magic lost-sales elimination, `Forecast + safety` offers equal capital efficiency with an **explicit statistical service-level dial (`z`)** and **automatic demand adaptation** when velocity shifts (a benefit that depends on the unmeasured hypothesis of how stale manual reorder levels become in real stores; baseline `reorder_level` values in `seed_shop.py` are synthetic).

---

## 6. Claims vs Evidence Table

| Claim | Measured Result | Verified Artifact / Source | Scope Caveat |
| --- | --- | --- | --- |
| Voice cascade slashes CPU latency while preserving structured accuracy | **`0.950 exact-cart (n=40, templated set)`** `[0.875, 1.000]` (`p50=92.4 ms`, `p95=17.2 s` escalated tail, `15%` (`6/40`) escalated; `85%` Tier 1 on dev & test) vs `qwen2.5:3b` LLM-only `0.650` (`p50=13.7 s`); **Externally Authored (Claude) (`n=30`)**: `0.733 [0.567, 0.867]` Exact Cart / `0.878` F1 (`p50=77.7 ms`, `3.3%` escalated) vs LLM-only `0.667` (`0.944` F1, `18.8 s` p50 / `52.9 s` p95) | [latest.md](backend/evals/results/latest.md), [docs/test-report.md](docs/test-report.md) | Templated `voice_gold.jsonl` is optimistic; on unseen external phrasing (`n=30`), Tier 1 was overconfident (`0.85-0.90`) on 7 of 8 errors and missed escalation; zero tuning done |
| Copilot cascade stays grounded & safe under prompt injection | **`16/16` on a self-written red-team suite** (`1.000` groundedness); **Externally Authored (Claude) (`agent_gold_human.jsonl`, `n=25`, untuned)**: Cascade **`0.720 [0.520, 0.880]`** (`18/25`, `28%` escalated) ties Deterministic-only `0.720`, beating LLM-only `0.600 [0.400, 0.760]` (`7.45 s` p50 / `13.71 s` p95) | [agent_latest.md](backend/evals/results/agent_latest.md), [docs/test-report.md](docs/test-report.md) | Cascade fixed `agh-25` injection but broke `agh-10` on escalation (`+1 / -1`); `_is_unsafe_request` missed Hinglish `agh-24` (`"maaf kar do"`), though `TOOL_REGISTRY` allows zero mutations |
| Asymmetric `3:1` stockout loss shifts model choice toward zero-bias forecasters | `leakage unit test passes` (`test_forecast_no_future_leakage`); fast switches `croston_sba -> ewma` (`asym 0.9438` vs `1.0315`); medium switches `-> lightgbm` (`1.2459` vs `1.3067`) | [forecast_latest.md](backend/evals/results/forecast_latest.md) | Stationary synthetic Poisson+calendar series; intermittent WAPE remains `>1.16` |
| Forecast policy trades off working capital equivalently to well-tuned reorder levels | Frontier overlaps across 20 seeds; forecast wins at `z >= 1.65` (`healthy`/`average`), `z >= 1.00` (`stressed`), loses at low `z` | [policy_latest.md](backend/evals/results/policy_latest.md), [policy_tradeoff.png](backend/evals/results/policy_tradeoff.png) | Baseline `reorder_level` values in `seed_shop.py` are synthetic |
| Dukaan Score preserves profile ranking & internal monotonic consistency | `healthy=846 > average=753 > stressed=581` (`profile ranking preserved under +/-20% weight shifts` across `10` perturbations); 200-shop `rho=0.9619 [0.9455, 0.9708]` | [score_latest.md](backend/evals/results/score_latest.md), [score_validity_latest.md](backend/evals/results/score_validity_latest.md) | Weights are hand-set; 200-shop test checks synthetic pipeline monotonicity, not real defaults |
| Security guardrails enforce single-use HITL confirmation & multi-tenancy | `48/48` pytest pass (`79%` cov); token replay/expiry/tamper/cross-tenant blocked; Firebase auth `implemented; real Firebase login not yet tested on a device` | [docs/test-report.md](docs/test-report.md), [docs/threat-model.md](docs/threat-model.md) | `firestore.rules` written, statically tested; not emulator-verified |
| GitHub Actions CI verifies backend, Flutter, hygiene/secrets, evals & APK build | All `5/5` CI jobs passing on `fbb6378` (including `apk-build`; `179.7 MB` APK installed via ADB on Realme phone) | [CI Run 47543504706](https://github.com/Sergiomarquina1111/KiranaOS/actions/runs/47543504706) | Interactive on-device walkthrough, mic ASR & Firebase sign-in still untested |

---

## 7. Limitations & Synthetic Data Disclosures

1. **Synthetic Store Generator (`backend/seed/seed_shop.py`):** 60 SKUs, 15 customers, synthetic `reorder_level` targets, and Poisson demand modulated by fixed weekday (`1.28x`), payday (`1.32x`), and festival (`1.50x`) multipliers exclude stockout censoring, bargaining/price overrides, and messy loose-weight kirana billing.
2. **Dataset Circularity & Small Held-Out `n`:** `voice_gold.jsonl` (`n=40` test) and `agent_gold.jsonl` (`n=15` test) were authored alongside the deterministic rules. The untuned **Externally Authored (Claude)** benchmarks (`voice_gold_human.jsonl` `n=30`, `agent_gold_human.jsonl` `n=25`) remain small-`n` benchmarks (`3.3-4.0` percentage points per row) and zero thresholds or rules were tuned on them. See [docs/eval_validity.md](docs/eval_validity.md).
3. **Hardware Latency & Replay Cache:** Local CPU inference with `qwen2.5:3b` takes `~3.8-9.5 s` warm/cold and creates a `~13.7-17.2 s` (`p95`) escalated tail latency; `LLM_MODE=replay` accelerates live UI demos from cached responses rather than live decoding.
4. **Unverified Hardware Integrations:** While CI APK compilation succeeded (`runs/47543504706`) and the debug APK installed onto Realme hardware via ADB, an interactive phone UI walkthrough, live mic ASR, WhatsApp deep links, barcode camera scanning, live Firestore Emulator rule execution (`rules written, statically tested; not emulator-verified`), and real Firebase login on a device remain unverified.

---

## 8. Viva FAQ (Examiner Questions)

1. **Why use a confidence-gated cascade instead of sending every voice or chat query to the LLM?**
   Empirical ablations show Tier 1 handles **85% on the dev set and 85% (6/40 escalated) on templated test** at `92.39 ms` median latency (with a `~17.2 s` p95 tail on escalated CPU calls), lifting templated exact-cart accuracy (`0.875 -> 0.950`, CI `[0.875, 1.000]`) while avoiding `13.7 s` (`p50`) per query on `qwen2.5:3b` (`0.650` Exact Cart). On the untuned **Externally Authored (Claude)** set (`n=30`), Tier 1 + Cascade scored `0.733` Exact Cart vs LLM-only `0.667`, but revealed Tier 1 overconfidence (`0.85-0.90`) on 7 of 8 failures where `qwen2.5:3b` achieved higher Item F1 (`0.944` vs `0.878`) ([latest.md](backend/evals/results/latest.md), [docs/test-report.md](docs/test-report.md)).
2. **Why run local 3B Ollama (`qwen2.5:3b`) instead of calling a frontier cloud API for everything?**
   Kirana margins are thin and counter connectivity fluctuates; keeping parsing local eliminates API spend (`$0.0000 / 1k` tokens) and preserves data privacy while capping GPU-free CPU load via `num_ctx=1024`, `num_predict=128`, and `keep_alive=10m` (optional Gemini Tier 3 stays behind `GEMINI_TIER3_ENABLED`).
3. **How do guardrails stop the Copilot agent from corrupting balances or placing unauthorized POs?**
   `TOOL_REGISTRY` exposes only read and draft tools (zero mutations). Draft tools store `status="draft"` and return a single-use HMAC-SHA256 `confirmation_token` (`300 s` TTL, bound to `uid`, `action_id`, and payload SHA-256) that must be tapped by the user and verified inside an atomic `execute_agent_action` lock/transaction (`409` on replay). See [docs/threat-model.md](docs/threat-model.md).
4. **Why use synthetic data, and how should evaluators interpret your metrics?**
   Without access to real shop POS ledgers or MSME loan defaults, synthetic multi-profile generation (`healthy`, `average`, `stressed`) lets us test leak-free pipeline boundaries and edge cases reproducibly (`seed=42`). All synthetic accuracy and simulation figures are upper-bound engineering benchmarks, explicitly disclosed in [docs/eval_validity.md](docs/eval_validity.md).
5. **Isn't the forecast policy gain just coming from holding more stock? Couldn't I raise `reorder_level`?**
   Yes, our unmatched `1.0x` snapshot mostly held more buffer. When we ran a matched-inventory sweep across `m in [0.6..2.5]` (`eval_policy.py`), both curves traced an equivalent working-capital frontier; `Forecast + safety` outperforms scaled baseline mainly at high service targets (`z >= 1.65`) while offering automatic demand adaptation and an explicit `z` dial ([policy_latest.md](backend/evals/results/policy_latest.md)).
6. **Why did the baseline have a lower stockout rate than Forecast on the `stressed` shop (`0.41%` vs `0.59%`)?**
   Because `seed_shop.py` keeps static catalog `reorder_level` values unchanged even when `stressed` sales drop to `0.65x`, causing the `1.0x` baseline to over-hold inventory (`Rs 25,386` vs `Rs 23,999`). Under matched inventory (`z=1.00..2.00`), the forecast policy adapts downward and achieves lower lost sales (`-Rs 82` to `-Rs 668`).
7. **Why add a `3:1` asymmetric stockout penalty in forecast selection, and did it change anything?**
   Under-forecasting risks lost daily counter sales while minor over-forecasting mostly shifts timing on staples. Replacing symmetric WAPE selection on early cutoffs switched `fast` from negatively biased `croston_sba` (`-0.0859` bias) to `ewma` (`-0.0024` bias, test asym cost `0.9438` vs `1.0315`) and `medium` to pooled `lightgbm` (`1.2459` vs `1.3067`), though test margins are modest ([forecast_latest.md](backend/evals/results/forecast_latest.md)).
8. **Why does simple `ewma` match or beat `lightgbm` on fast/intermittent SKUs, and why is intermittent WAPE `> 1.0`?**
   With only ~60-90 days of sparse Poisson daily counts per SKU, heavy tree lag models overfit small noise whereas `ewma` and `croston_sba` preserve smooth level estimates cleanly. Sparse SKUs (`~0.35` units/day) have extreme day-to-day zero variance, making single-week point forecasts inherently noisy (`WAPE 1.17-1.31`).
9. **What does the `0.9619` Spearman correlation on 200 synthetic shops prove vs NOT prove?**
   Because the generator's `latent_z` parameter drives the same operational KPIs read by `compute_score_from_state`, `rho=0.9619` only confirms internal monotonic consistency (checking the scorecard pipeline has no sign inversions, plus expected middle-decile Gaussian scatter such as `D5` dipping to `573`). It is **not** predictive credit-default validation ([score_validity_latest.md](backend/evals/results/score_validity_latest.md)).
10. **How is prompt injection defended if malicious text enters a customer note or chat prompt?**
    Planner tool selection ignores free-form instructions outside the strict Pydantic schema + `TOOL_REGISTRY` allowlist (zero mutation tools exist); `sanitizer.py` strips injection phrases/tags and wraps tool data in `<tool_data untrusted="true">`; `groundedness.py` verifies numbers and entities match tool outputs (`16/16` on a self-written red-team suite; on external test `agent_gold_human.jsonl`, `TOOL_REGISTRY` blocked mutations on `agh-24`/`agh-25`, though deterministic `_is_unsafe_request` missed Hinglish `"maaf kar do"` until escalated/reported honestly).
11. **Why require an explicit `AUTH_MODE=dev` flag for demos instead of disabling auth cleanly for testing?**
    Defaulting `AUTH_MODE=firebase` (`AUTH_ENABLED=true`) is implemented (real Firebase login not yet tested on a device) and fails closed (`401` tested in CI without `AUTH_MODE=dev`), preventing accidental unauthenticated exposure if env config is omitted ([docs/threat-model.md](docs/threat-model.md)).
12. **What parts of Kirana OS v2 are currently unverified on real hardware or human data?**
    Live Firebase Emulator execution (`firestore.rules` are written, statically tested; not emulator-verified), real Firebase login on a physical device, interactive Realme phone UI walkthrough (mic ASR, WhatsApp app launch, barcode camera), and larger merchant-recorded voice corpora beyond the small-`n` Externally Authored (Claude) sets (`n=30` voice, `n=25` agent) ([docs/test-report.md](docs/test-report.md)).
