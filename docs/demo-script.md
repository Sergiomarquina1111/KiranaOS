# Kirana OS v2 — 3-Minute Demo Script & Run Guide

## Prerequisites

1. **Start Demo Backend** (seeds 30-day `healthy` profile, sets `AUTH_MODE=dev` and `LLM_MODE=replay`, binds `0.0.0.0:8000` by default):
   ```bash
   make demo
   ```
   On Windows PowerShell without `make`:
   ```powershell
   cd backend
   $env:PORT = "8001"   # optional if another local service occupies port 8000
   .\.venv\Scripts\python.exe -m scripts.run_demo
   ```
   Verify `http://localhost:8000/health` (or `:8001/health`) returns `"status": "ok"`, `"demo_mode": true`, `"llm_mode": "replay"`.

2. **Run Flutter App**
   - **Android Emulator** (`10.0.2.2` maps cleanly to host `localhost`):
     ```bash
     flutter run --dart-define=DEMO=true --dart-define=API_BASE_URL=http://10.0.2.2:8000
     ```
   - **Physical Phone on Same Wi-Fi LAN** (replace `<LAN_IP>` with your PC IPv4 address from `ipconfig` / `hostname -I`):
     ```bash
     flutter run --dart-define=DEMO=true --dart-define=API_BASE_URL=http://<LAN_IP>:8000
     ```
   - **Authenticated Mode (Firebase Auth enabled, default `AUTH_MODE=firebase` on server):**
     ```bash
     flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
     ```

---

## 3-Minute Live Demo Script

### Minute 0:00 - 0:45 | Counter Voice Billing + Idempotent Checkout
1. Open **Home** tab (`Aaj ki bikri`, `Udhaar outstanding`, `Dukaan Score`, and `Top Stockout Risks` load live from FastAPI).
2. Tap **Bolo aur bill banao** (or the mic FAB) -> speak/type `"do parle g, ek maggi, sharma ji ke khate me"`.
3. Point out the **Tier 1 / Tier 2 badge + confidence**, edit quantity with `+`/`-`, confirm customer selection, and tap **One-Tap Checkout** (client attaches UUID v4 `idempotency_key`).
4. Switch to **POS** tab -> show **Cash / UPI / Udhaar** selector and demonstrate credit-limit rejection if exceeding customer headroom.

### Minute 0:45 - 1:45 | Udhaar Aging & Confirmed WhatsApp Reminder
1. Open **Udhaar** tab -> filter by **30+d Overdue** chip.
2. Open **Ravi Kumar** -> inspect ledger entries (`credit` vs `settlement`).
3. Tap **WhatsApp Draft** -> Copilot drafts a polite Hinglish reminder card -> show that the shopkeeper can **edit the message** before confirming and launching WhatsApp (`url_launcher`).
4. Tap **Settle Part/Full** -> record a partial ₹500 settlement -> balance updates live across Udhaar, Home, and Dukaan Score.

### Minute 1:45 - 3:00 | Dukaan Copilot & 300-900 Loan Scorecard
1. Return to **Home** -> tap **Daily Brief** (or open **Copilot** tab).
2. Inspect the **Grounded badge (`100%`)**, open **Show reasoning trace** (showing tool names, args, outputs, latencies), and tap **Confirm & Execute** on the draft purchase order action card (sends single-use HMAC `confirmation_token`).
3. Open **Score** tab -> show the `300-900` gauge, reconciled per-factor points + reason codes, tap **Improve +40 pts** counterfactual simulator, and open **View Lender Summary**.
