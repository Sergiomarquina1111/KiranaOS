# Kirana OS

**Kirana OS: Voice-first, local-AI shop assistant for Indian kirana stores** (**Flutter + FastAPI + Firebase/In-Memory + Local Ollama**).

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

## Full version (v0.3): backend, login, scan-to-sell, and voice assistant

There are three build files:

- **`build_backend.bat`** sets up and runs the backend. Run it from "x64 Native Tools Command Prompt for VS". It installs Python packages, llama.cpp (OpenCL, with CPU fallback), the AI model, and sample products, then starts the server. Leave its window open.
- **`build_flutter.bat`** sets up and runs the Flutter app. Run it once the backend is up.
- **`build.bat`** runs both: it opens the backend in its own window, then starts the Flutter app.

Double-clicking also works, because the backend file finds Visual Studio on its own. It installs and sets up:

- Python environment and backend packages (FastAPI, Firebase)
- The local AI engine (llama.cpp), built with OpenCL for PCs without an NVIDIA GPU. It falls back to a CPU build if OpenCL is not available.
- The AI model (about 2 GB, downloaded once)
- Android permissions for camera, microphone, and internet
- Sample products in Firestore (once)
- The backend server, in its own window
- The Flutter app, on your emulator or phone

Before the first run, copy these files into place (they are not in this zip because they contain your private keys):

- `lib\firebase_options.dart` (from `flutterfire configure`)
- `backend\serviceAccountKey.json` (from the Firebase console)

Optional: set `UPI_VPA` in `backend\.env` to your UPI ID to show payment QR codes.

### Using the voice assistant (English)

1. Open the app, sign in, and tap the mic icon at the top of the Sell screen.
2. Tap the mic and say, for example: "five Parle-G and two Rin sold".
3. Check the list and total on the screen, then tap **Paid in cash** or **Show UPI QR**.
4. Ask questions too, such as "how much Maggi is left?"

Nothing is saved until you confirm. Stock is checked again at the moment of saving.

### Files

- `build.bat`: the single build and run file
- `backend\app\services\llm.py`: loads the llama.cpp model
- `backend\app\services\voice_agent.py`: plans, checks, and saves voice commands
- `backend\app\routes\agent.py`: `/agent/command` (understand) and `/agent/confirm` (save)
- `lib\screens\voice_command_screen.dart`: the voice screen
- `OPENCL_NOTES.txt`: what to do if the OpenCL build does not work
- `docs\SETUP_FIREBASE.md`: one-time Firebase setup

### Future scope

- Hindi, Marathi, and other Indian languages (the speech and the model prompt both need changing)
- Udhaar and reminders through voice
- A payment provider integration so UPI payments are confirmed automatically
