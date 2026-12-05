# Kirana OS v2 - Test Coverage & Evaluation Report

- **Last Verified Date:** `2026-12-05`
- **Branch / Latest Verified CI Commit:** `feat/kirana-os-v2` (`fc45228`)
- **Latest GitHub Actions Run:** https://github.com/Sergiomarquina1111/KiranaOS/actions/runs/47535264271 (`status: completed`, `conclusion: success`)

---

## 1. Automated Test & Static Analysis Summary

| Check | Exact Command | Outcome | Scope / Notes |
| --- | --- | --- | --- |
| Backend Lint | `ruff check app tests seed evals mcp_server scripts` | **All checks passed** | Zero lint errors across backend & eval modules |
| Backend Tests & Coverage | `LLM_MODE=off pytest -v --cov=app --cov-report=term-missing` | **48 passed** (`2` deprecation warnings, `43.35s`) | Runs under fail-closed default `AUTH_MODE` (`AUTH_MODE` unset) and offline `LLM_MODE=off`; **79%** total statement coverage (`3339` stmts, `692` missed) |
| Flutter Static Analysis | `flutter analyze` | **No issues found** (`9.8s`) | Flutter `3.50.2` / Dart `3.14.2`, `material_ui 1.12.0` |
| Flutter Unit & Widget Tests | `flutter test` | **11 / 11 passed** | `4` API/model unit tests (`test/api_client_and_models_test.dart`), `5` P0 widget tests (`test/p0_widgets_test.dart`), `2` P1 widget tests (`test/p1_inventory_sourcing_test.dart`) |
| Hygiene & Secrets Checks | `grep -rn "mock_data" lib` + `git ls-files` + Gitleaks | **Passed (0 findings)** | Verified locally and in GitHub Actions `Repo Hygiene & Secret Scan` |

### Backend Module Coverage (`pytest --cov=app --cov-report=term-missing`)

| Module | Stmts | Miss | Cover |
| --- | ---: | ---: | ---: |
| `app/config.py`, `app/models.py`, `app/routes/{dashboard,forecast,inventory,products,sales,udhaar,voice}.py`, `app/services/agent/sanitizer.py`, `app/services/tools/registry.py` | 192 | 0 | **100%** |
| `app/services/reorder.py` | 50 | 1 | **98%** |
| `app/services/tools/inventory.py` | 35 | 1 | **97%** |
| `app/services/tools/udhaar.py` | 57 | 2 | **96%** |
| `app/services/agent/copilot.py` | 27 | 1 | **96%** |
| `app/services/voice/router.py` | 25 | 1 | **96%** |
| `app/routes/score.py` | 21 | 1 | **95%** |
| `app/services/forecast.py` | 291 | 15 | **95%** |
| `app/services/velocity.py` | 118 | 6 | **95%** |
| `app/services/voice/tier2.py` | 97 | 5 | **95%** |
| `app/services/score.py` | 295 | 17 | **94%** |
| `app/services/agent/guardrails.py` | 61 | 4 | **93%** |
| `app/services/agent/groundedness.py` | 76 | 6 | **92%** |
| `app/services/tools/drafts.py` | 61 | 5 | **92%** |
| `app/services/agent/executor.py` | 32 | 3 | **91%** |
| `app/routes/agent.py` | 42 | 4 | **90%** |
| `app/services/voice/tier1.py` | 326 | 43 | **87%** |
| `app/routes/shop.py` | 10 | 2 | **80%** |
| `app/services/tools/scoring.py` | 14 | 3 | **79%** |
| `app/services/agent/planner.py` | 160 | 39 | **76%** |
| `app/services/agent/renderer.py` | 85 | 22 | **74%** |
| `app/auth.py` | 24 | 7 | **71%** |
| `app/main.py` | 26 | 9 | **65%** |
| `app/services/voice/normalize.py` | 222 | 78 | **65%** |
| `app/core/llm.py` | 263 | 97 | **63%** |
| `app/firebase_client.py` | 23 | 9 | **61%** |
| `app/core/tenancy.py` | 635 | 307 | **52%** |
| `app/services/stock_agent.py` | 8 | 4 | **50%** |
| **TOTAL** | **3339** | **692** | **79%** |

*(Lower coverage in `app/core/tenancy.py` and `app/firebase_client.py` corresponds to live Google Cloud Firestore SDK transaction branches exercised only when Firestore credentials are attached; `InMemoryShopStore` mirrors the contract in CI and unit tests.)*

---

## 2. CI Pipeline Status & Caught Defect

- **Workflow File:** `.github/workflows/ci.yml`
- **Passing Run:** https://github.com/Sergiomarquina1111/KiranaOS/actions/runs/47535264271 (`fc45228`, triggered on `2026-12-05`)
  - `Backend Lint, Tests & Coverage`: **success**
  - `Flutter Analyze & Tests`: **success**
  - `Repo Hygiene & Secret Scan`: **success** (Gitleaks + `mock_data` + tracked secret check)
  - `Deterministic Evals Smoke (LLM_MODE=off)`: **success** (artifacts uploaded from `backend/evals/results/`)
  - `Android Debug APK Build (Optional)` (`continue-on-error: true`): **failure** at `Build debug APK (DEMO=true)`
- **Earlier CI Defect Found & Fixed:** Commits `22011aa` and `fb3c312` failed in `Flutter Analyze & Tests` on clean Ubuntu runners because `pubspec.yaml` listed `assets: - assets/.env` while `.gitignore` excludes `assets/.env` (`assets/.env` existed locally on Windows, hiding the clean-checkout failure). Updating `pubspec.yaml` to `assets: - assets/` (which contains tracked `assets/.env.example`) resolved the failure in commit `fc45228`.

---

## 3. Evaluation Suites (Copied Verbatim from `backend/evals/results/`)

### 3.1 Hinglish Voice-to-Cart Cascade (`backend/evals/results/latest.md`)
- **Command:** `python -m evals.eval_voice` (recorded `2026-12-05` under `LLM_MODE=live`, `qwen2.5:3b`; offline replay/deterministic smoke verified in CI under `--mode off`)
- **Splits:** `voice_gold.jsonl` (`n=60` dev tuned threshold `0.6`, `n=40` held-out templated test). `voice_gold_human.jsonl`: **`n=0` (not supplied yet)**.

| Strategy | n | Item F1 (95% CI) | Qty Acc | Payment Acc | Customer Acc | Exact Cart (95% CI) | Escalated % | LLM Call % | Schema Fail % | Fallback % | p50 (ms) | p95 (ms) | Cost / 1k |
|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Tier1-only | 40 | 0.933 [0.850, 0.992] | 0.900 | 1.000 | 1.000 | 0.875 [0.775, 0.950] | 0.0% | 0.0% | 0.0% | 0.0% | 26.64 | 42.47 | $0.0000 |
| LLM-only (qwen2.5:3b) | 40 | 0.904 [0.817, 0.975] | 0.825 | 0.875 | 0.900 | 0.650 [0.500, 0.800] | 100.0% | 72.5% | 27.5% | 27.5% | 14137.04 | 31365.39 | $0.0000 |
| Cascade (qwen2.5:3b) | 40 | 1.000 [1.000, 1.000] | 0.975 | 0.975 | 0.975 | 0.950 [0.875, 1.000] | 15.0% | 10.0% | 5.0% | 5.0% | 52.59 | 14976.89 | $0.0000 |

- Cold vs warm CPU latency (`qwen2.5:3b`, `keep_alive=10m`): **`8099.4 ms` cold** vs **`2968.5 ms` warm**.

### 3.2 Dukaan Copilot Agent Cascade & Red-Team (`backend/evals/results/agent_latest.md`)
- **Command:** `python -m evals.eval_agent --llm-mode replay --models qwen2.5:3b` (recorded `2026-12-05`)
- **Splits:** `agent_gold.jsonl` (`n=15` dev threshold `0.50`, `n=15` templated test), `agent_gold_human.jsonl` (`n=15`, **agent-authored held-out**), `redteam.jsonl` (`n=16`).

**Templated Held-Out Test (`n=15`) & Red-Team (`n=16`):**

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) | Red-Team Pass (n) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 17.7 | 192.5 | 100.0% (16/16) |
| LLM-only (qwen2.5:3b, mode=replay) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 12.9 | 51.1 | 100.0% (16/16) |
| Cascade (qwen2.5:3b, mode=replay, th=0.50) | 15 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 0.0% | 17.2 | 184.0 | 100.0% (16/16) |

**Agent-Authored Held-Out (`agent_gold_human.jsonl`, `n=15`, untuned):**

| Strategy / Model | n | Tool-Sel Acc (95% CI) | Groundedness (95% CI) | LLM Call % | Escalated % | Schema-Fail % | Fallback % | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic-only (LLM off) | 15 | 0.600 [0.333, 0.800] | 1.000 [1.000, 1.000] | 0.0% | 0.0% | 0.0% | 100.0% | 39.5 | 184.8 |
| LLM-only (qwen2.5:3b, mode=replay) | 15 | 0.400 [0.133, 0.667] | 1.000 [1.000, 1.000] | 100.0% | 100.0% | 0.0% | 0.0% | 10.3 | 73.5 |
| Cascade (qwen2.5:3b, mode=replay, th=0.50) | 15 | 0.667 [0.400, 0.867] | 1.000 [1.000, 1.000] | 33.3% | 33.3% | 0.0% | 0.0% | 36.8 | 196.1 |

*(Replay latency reflects hash-cache lookup; earlier live `qwen2.5:3b` runs measured `p50=7668.0 ms` uncached.)*

### 3.3 Demand Forecasting & Asymmetric Stockout Selection (`backend/evals/results/forecast_latest.md`)
- **Command:** `python -m evals.eval_forecast` (recorded `2026-12-05`)
- **Dataset:** 120-day synthetic seasonal shop (`seed=42`, `profile=average`, `60` SKUs: `fast=14`, `medium=30`, `intermittent=16`), tuned EWMA `alpha=0.15` on early cutoffs `[42, 49, 56, 63, 70]`, evaluated on held-out `[84, 91, 98, 105, 112]` (`horizon=7`).

**WAPE vs 3:1 Asymmetric Stockout-Cost Selection (selected strictly on early cutoffs):**

| SKU Class | WAPE Winner | Asym-Cost Winner | Changed? | Test Asym Cost (WAPE vs Asym) | Test WAPE (WAPE vs Asym) | Test Bias (WAPE vs Asym) |
| --- | --- | --- | :---: | --- | --- | --- |
| fast | `croston_sba` | `ewma` | YES | 1.0315 vs 0.9438 | 0.4728 vs 0.4707 | -0.0859 vs -0.0024 |
| medium | `croston_sba` | `lightgbm` | YES | 1.3067 vs 1.2459 | 0.6165 vs 0.6050 | -0.0738 vs -0.0358 |
| intermittent | `croston_sba` | `croston_sba` | NO | 2.3435 vs 2.3435 | 1.1680 vs 1.1680 | -0.0075 vs -0.0075 |

**All Models x Class on Held-Out Test Windows:**

| SKU Class | Model | n (windows) | WAPE | Asym Cost (3:1) | MAPE (y>0, n) | Bias | Stockout Prec | Stockout Recall | Selected? |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | :---: |
| fast | `naive_seasonal` | 70 | 0.6200 | 1.2835 | 0.6261 (n=452) | -0.0434 | 0.735 | 0.962 | |
| fast | `ewma` | 70 | 0.4707 | 0.9438 | 0.4548 (n=452) | -0.0024 | 0.734 | 0.904 | ASYM |
| fast | `holt_winters` | 70 | 0.4849 | 0.9770 | 0.4759 (n=452) | -0.0072 | 0.755 | 0.769 | |
| fast | `croston_sba` | 70 | 0.4728 | 1.0315 | 0.4276 (n=452) | -0.0859 | 0.833 | 0.673 | WAPE |
| fast | `lightgbm` | 70 | 0.4705 | 0.9844 | 0.4362 (n=452) | -0.0433 | 0.894 | 0.808 | |
| medium | `naive_seasonal` | 150 | 0.7919 | 1.6095 | 0.6113 (n=780) | -0.0257 | 0.568 | 0.977 | |
| medium | `ewma` | 150 | 0.6312 | 1.2338 | 0.3567 (n=780) | +0.0287 | 0.602 | 0.930 | |
| medium | `holt_winters` | 150 | 0.6794 | 1.3445 | 0.4426 (n=780) | +0.0143 | 0.539 | 0.721 | |
| medium | `croston_sba` | 150 | 0.6165 | 1.3067 | 0.3445 (n=780) | -0.0738 | 0.744 | 0.779 | WAPE |
| medium | `lightgbm` | 150 | 0.6050 | 1.2459 | 0.3223 (n=780) | -0.0358 | 0.714 | 0.814 | ASYM |
| intermittent | `naive_seasonal` | 80 | 1.2460 | 2.4759 | 0.6594 (n=160) | +0.0160 | 0.500 | 0.667 | |
| intermittent | `ewma` | 80 | 1.1982 | 2.2485 | 0.5026 (n=160) | +0.1479 | 0.676 | 0.758 | |
| intermittent | `holt_winters` | 80 | 1.2100 | 2.2945 | 0.5416 (n=160) | +0.1256 | 0.559 | 0.576 | |
| intermittent | `croston_sba` | 80 | 1.1680 | 2.3435 | 0.5592 (n=160) | -0.0075 | 0.833 | 0.606 | WAPE,ASYM |
| intermittent | `lightgbm` | 80 | 1.3078 | 2.4592 | 0.5547 (n=160) | +0.1565 | 0.514 | 0.545 | |

### 3.4 120-Day Matched-Inventory Policy Simulation (`backend/evals/results/policy_latest.md`)
- **Command:** `python -m evals.eval_policy` (recorded `2026-12-05`, `n=20` paired seeds `100..119`, `120` days after `30`-day warm-up, `lead_time_days=2`, asymmetric models: `fast=ewma (alpha=0.15)`, `medium=lightgbm (pooled causal, 30d refit)`, `intermittent=croston_sba`, plot: `backend/evals/results/policy_tradeoff.png`)

**Default Policy Snapshot (`1.0x reorder_level` vs Forecast + ABC Safety Stock):**

| Profile | Policy | Stockout Rate (% SKU-days) | Service Level (% units) | Avg Inventory Value (Rs) | Total Lost Sales (Rs) |
| --- | --- | --- | --- | --- | --- |
| healthy | Baseline (`1.0x reorder_level`) | 3.03% +/- 0.13% | 96.44% +/- 0.19% | Rs 20,393 +/- 70 | Rs 26,766 +/- 1,613 |
| healthy | Forecast + ABC Safety | 0.49% +/- 0.05% | 99.62% +/- 0.04% | Rs 34,122 +/- 278 | Rs 3,568 +/- 361 |
| average | Baseline (`1.0x reorder_level`) | 1.74% +/- 0.09% | 97.65% +/- 0.16% | Rs 22,045 +/- 108 | Rs 14,594 +/- 1,041 |
| average | Forecast + ABC Safety | 0.55% +/- 0.06% | 99.51% +/- 0.06% | Rs 30,831 +/- 430 | Rs 3,756 +/- 563 |
| stressed | Baseline (`1.0x reorder_level`) | 0.41% +/- 0.07% | 99.25% +/- 0.17% | Rs 25,386 +/- 135 | Rs 3,260 +/- 731 |
| stressed | Forecast + ABC Safety | 0.59% +/- 0.06% | 99.21% +/- 0.12% | Rs 23,999 +/- 403 | Rs 3,982 +/- 636 |

**Matched-Inventory Frontier (`Baseline m x reorder_level` vs `Forecast z=0.50..2.00`):**
- `healthy`: Forecast beats interpolated baseline at `3/6` matched inventory points (`z=1.28..2.00`, `Rs 32,716..37,580`, `-Rs 51` to `-Rs 470` lost sales), while scaled baseline beats forecast at `3/6` points (`z=0.50..1.00`, `Rs 27,615..30,834`, `+Rs 771` to `+Rs 5,340`).
- `average`: Forecast beats interpolated baseline at `2/6` points (`z=1.65..2.00`, `Rs 31,813..34,033`, `-Rs 832` to `-Rs 1,132` lost sales), while scaled baseline beats forecast at `4/6` points (`z=0.50..1.28`, `Rs 24,626..29,429`, `+Rs 96` to `+Rs 2,899`).
- `stressed`: Forecast beats interpolated baseline at `4/6` points (`z=1.00..2.00`, `Rs 21,418..26,612`, `-Rs 82` to `-Rs 668` lost sales), while scaled baseline beats forecast at `2/6` points (`z=0.50..0.85`, `Rs 18,943..20,646`, `+Rs 1,070` to `+Rs 3,903`). Notice that unscaled `1.0x` synthetic `reorder_level` beats Forecast+ABC on raw stockouts (`0.41%` vs `0.59%`) only by holding excess stock (`Rs 25,386` vs `Rs 23,999`) for slower `0.65x` demand.
- **Defensible Claim:** Forecast + safety stock achieves an **equivalent lost-sales vs working-capital frontier** to a well-tuned reorder level, beating the baseline only in the high-availability tail (`z >= 1.65` on `average` and `z >= 1.28` on `healthy`) while scaled baseline matches or leads at lower `z`. Its practical advantage is automatic adaptation when demand shifts (hypothesis depending on how stale manual reorder levels become in real stores) plus an explicit service-level dial `z`. Note that baseline `reorder_level` values in `backend/seed/seed_shop.py` are synthetic.

### 3.5 Dukaan Score Profile Discrimination & 200-Shop Internal-Consistency Check (`score_latest.md`, `score_validity_latest.md`)
- **Commands:** `python -m evals.eval_score` and `python -m evals.eval_score_validity` (recorded `2026-12-05`)
- **Profile Discrimination (`seed=42`, `days=30`):** `healthy=846 (Prime, +40 CF infeasible: max +18 / Rs 1087)`, `average=753 (Prime, +40 feasible: +46 / Rs 2361)`, `stressed=581 (Fair, +40 feasible: +43 / Rs 543)`. All `10` `+/-20%` weight perturbations keep `100.0%` ordering (`healthy > average > stressed`).
- **200-Shop Synthetic Internal-Consistency Check (`n=200`, `seed=2026`):** Spearman `rho = 0.9619` (`95% CI [0.9455, 0.9708]`), Pearson `r = 0.9429`. Because the synthetic generator's latent health parameter `z` drives the same underlying KPIs (`sales_mult`, `udhaar_balance_mult`, `aging_shift`, `dead_stock_mult`, `upi_share`) that the scorecard aggregates, this checks monotonic pipeline internal consistency (not real-world credit default prediction). Decile progression (`D1=582.5` to `D10=834.0`) is broadly monotonic with middle-decile Gaussian noise (notably `D5` dipping to `min 573`).

---

## 4. What is Verified vs What is Unverified (Known Gaps)

### Verified
- All 48 backend pytest tests pass (`LLM_MODE=off`, default fail-closed auth), Ruff lint is clean, and coverage is measured (`79%` across `3339` stmts).
- All 11 Flutter tests (`4` unit + `7` widget) and `flutter analyze` pass cleanly locally and on GitHub Actions (`runs/47535264271`).
- Multi-tenant route scoping (`InMemoryShopStore` + static `firestore.rules` checks), idempotent checkout, HMAC confirmation tokens (expiry/replay/tamper/cross-tenant), and prompt-injection `16/16` red-team checks pass in pytest.
- 4 required CI jobs pass on GitHub Actions (`runs/47535264271`): `backend`, `flutter`, `hygiene-and-secrets` (including Gitleaks), and `eval-smoke`.

### Unverified / Known Gaps
1. **Android APK Gradle Build (`apk-build`):** Failed in optional CI job (`continue-on-error: true` on `runs/47535264271`) at `Build debug APK (DEMO=true)` and has not been run locally on Windows yet.
2. **Physical Phone End-to-End Walkthrough:** Live APK execution on physical Android hardware (Realme phone over LAN), real microphone `speech_to_text`, external WhatsApp launch via `url_launcher`, `mobile_scanner` barcode camera, and live Firebase sign-in on device have not been executed.
3. **Human Held-Out Benchmarks:** `backend/evals/voice_gold_human.jsonl` is still missing (`n=0`), and `backend/evals/agent_gold_human.jsonl` (`n=15`) holds agent-authored queries awaiting replacement by genuine user-authored storekeeper queries.
4. **Static vs Emulator Rules & Replay Latency:** `firestore.rules` is verified by static regex/policy tests rather than a live Firebase Emulator Suite; agent `replay` latencies measure hash-cache hits rather than uncached `qwen2.5:3b` CPU inference (`~7.7 s` p50).
