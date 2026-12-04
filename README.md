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

## Full version (v0.2): backend, login, and scan-to-sell

- `build.bat` starts the Python backend (FastAPI + Firestore). It installs packages only on the first run.
- `build_flutter.bat` starts the Flutter app.
- Firebase setup, Firestore explained, and the one-time steps: `docs/SETUP_FIREBASE.md`.
- Your only manual edits are `backend\.env`, `assets\.env`, the service account key, and the output of `flutterfire configure`.
