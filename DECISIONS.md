# Kirana OS v2 — Engineering Decisions

1. **Flutter app location kept at repository root (`lib/`, `android/`, `ios/`, `pubspec.yaml`):**
   Moving Flutter files into `app/lib` would break existing Android Gradle bindings, `firebase.json` FlutterFire output paths, and `build_flutter.bat` without functional gain. All Flutter checks run against `lib/` directly (e.g., checking zero references to `mock_data` in `lib/`).

2. **Shop-scoped Firestore tenancy (`shops/{uid}/...`):**
   All operational collections (`products`, `sales`, `udhaar`, `udhaar/{cid}/entries`, `purchase_orders`, `agent_runs`, `idempotency`) live under `shops/{uid}` derived strictly from the verified Firebase ID token `uid` (or `AUTH_ENABLED=false` dev uid). Top-level `products/`, `sales/`, and `udhaar/` collections are removed from active routes and denied by `firestore.rules`.

3. **Transactional Storage Abstraction (`Firestore` + `InMemoryShopStore`):**
   To enable deterministic `pytest` execution and offline demos without exposing or requiring `serviceAccountKey.json` in CI, `core/tenancy.py` provides an identical transactional store interface backed by Firestore when credentials are configured (`STORAGE_BACKEND=auto|firestore`) and an isolated per-tenant in-memory store (`STORAGE_BACKEND=memory` or `auto` fallback when no service account key is present).

4. **Pydantic v2 compatibility on Python 3.12:**
   Pinned dependency versions in `backend/requirements.txt` are updated to Python 3.12 compatible ranges (`pydantic>=2.10,<3`) so fresh virtual environments build cleanly on Windows Python 3.12 and Linux CI.

5. **Idempotent Checkout & Backward-Compatible `/sales/scan`:**
   `POST /sales/checkout` handles multi-item carts, cash/UPI/udhaar, stock checks, credit-limit checks, and `idempotency_key` replay within a single atomic transaction. `POST /sales/scan` wraps a single-item checkout so existing v0.2 clients continue working during migration.

6. **Synthetic Data & Score Disclaimer:**
   All seeded shop history (`backend/seed/seed_shop.py`) is synthetic 30-day telemetry for engineering/ML evaluation and demonstration. Dukaan Score is an explainable scorecard with explicit reason codes, not a regulated credit bureau model.
