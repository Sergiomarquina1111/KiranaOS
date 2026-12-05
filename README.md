# Kirana OS — UI Prototype

A Flutter click-through prototype of the shopkeeper-facing app described in
the Kirana OS solution blueprint. Everything is mock data — there's no
backend, no real ASR, no real WhatsApp/ONDC integration. It's built to
demo the product experience and the five core loops:

1. **Home** — daily dashboard: sales, Udhaar outstanding, dead-stock alert, Dukaan Score
2. **Counter mic** — the voice-capture loop (tap "Simulate a sale" to see a transaction get parsed)
3. **Udhaar ledger** — customer list, balances, reminders, entry detail/history
4. **Inventory intelligence** — reorder alerts, dead stock, fast-moving SKUs
5. **Sourcing (ONDC)** — distributor price comparison and savings
6. **Dukaan Score & loans** — credit score dial, score factors, loan offers

## Design language

- **Colour**: bottle-green (`#0E5C4A`) as primary — trust, currency, a
  well-stocked shelf — with turmeric/marigold (`#E8A33D`) as the retail
  accent, on a warm ledger-paper background (`#FBF7F0`) instead of clinical
  white. Rust-red (`#B23A2E`) flags overdue Udhaar and dead stock.
- **Type**: Fraunces (serif) for big rupee figures and headline numbers —
  it's meant to read like a ledger book turned digital — paired with
  Manrope (sans) for every working UI element.
- Flat cards with hairline borders rather than drop shadows, to keep the
  "notebook" feel rather than a generic SaaS dashboard look.

## Running it (Visual Studio Code)

> Note: Flutter doesn't have first-class tooling inside *Visual Studio*
> (the C++/.NET IDE) — you'll want the **Flutter** and **Dart** extensions
> in **Visual Studio Code** instead. If you already have those installed,
> this drops straight in.

1. Unzip this folder and open it in VS Code.
2. Make sure the Flutter SDK is on your PATH (`flutter doctor` should pass).
3. Install dependencies:
   ```
   flutter pub get
   ```
4. Run on any connected device, emulator, or Chrome:
   ```
   flutter run
   ```

## Project structure

```
lib/
  main.dart                 # App entry + bottom-nav shell
  theme/app_theme.dart      # Colour, type, spacing tokens + ThemeData
  models/models.dart        # Transaction, UdhaarCustomer, InventoryItem, etc.
  data/mock_data.dart       # All mock/demo data lives here — swap for a real API later
  widgets/stat_card.dart    # Shared StatCard, StatusPill, SectionHeader
  screens/
    splash_screen.dart
    home_screen.dart
    voice_capture_screen.dart
    udhaar_screen.dart
    udhaar_customer_detail_screen.dart
    inventory_screen.dart
    sourcing_screen.dart
    lending_screen.dart
```

## Next steps to wire this up for real

- Replace `MockData` with API calls / local DB (the blueprint's SQLite-offline-first plan).
- Swap the "Simulate a sale" button on the Counter mic screen for a real
  ASR pipeline (Whisper Small/Tiny on the edge device, per the blueprint).
- Add state management (Riverpod/Provider) once data starts coming from
  a real source instead of static mock lists.
- Wire "Send reminder" to the WhatsApp Business API, "Order at best price"
  to the ONDC SNP, and "Check eligibility" to the NBFC LSP flow.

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
