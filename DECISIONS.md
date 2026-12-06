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
   All seeded shop history (`backend/seed/seed_shop.py`) is synthetic telemetry for engineering/ML evaluation and demonstration. Dukaan Score is an explainable scorecard with explicit reason codes and hand-set weights, not a regulated credit bureau model.

7. **Demo-Only Auth Opt-In (`AUTH_MODE=firebase|dev`) & Flutter `--dart-define`:**
   Production and default test runs enforce `AUTH_MODE=firebase` (`401` without Firebase Bearer token). Local counter demos must opt in explicitly via `AUTH_MODE=dev` (`make demo`, which seeds a 30-day healthy shop, runs `LLM_MODE=replay`, binds `0.0.0.0:8000`, and emits a startup security warning). Flutter connects cleanly to emulator (`10.0.2.2:8000`) or LAN IP via `--dart-define=API_BASE_URL=...` and `--dart-define=DEMO=true`.

8. **Riverpod State Management & Deleted `mock_data.dart`:**
   `lib/data/mock_data.dart` and all references were deleted. API calls go strictly through `ApiClient` (GET-only transient retries; client-generated UUID v4 `idempotency_key` on POST mutations) and `KiranaRepository` wired via `flutter_riverpod`.
