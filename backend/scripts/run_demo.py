"""Launch local KiranaOS demo server: 30d healthy seed + AUTH_MODE=dev + LLM_MODE=replay on 0.0.0.0:8000."""

from __future__ import annotations

import logging
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Explicitly opt into demo-only mode BEFORE importing app.* config
os.environ["AUTH_MODE"] = "dev"
os.environ["LLM_MODE"] = "replay"
os.environ["STORAGE_BACKEND"] = os.getenv("STORAGE_BACKEND", "memory")
os.environ["DEMO_SHOP_UID"] = os.getenv("DEMO_SHOP_UID", "demo-shop")

import uvicorn  # noqa: E402

from app.core.tenancy import create_shop_store  # noqa: E402
from seed.seed_shop import seed_shop_data  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kirana.demo")


def main() -> None:
    uid = os.environ["DEMO_SHOP_UID"]
    store = create_shop_store(uid)
    counts = seed_shop_data(store, seed=42, days=30, profile_type="healthy")
    logger.warning(
        "DEMO MODE STARTED (AUTH_MODE=dev, LLM_MODE=replay, uid=%s): seeded %s SKUs, %s customers, %s sales.",
        uid,
        counts["products"],
        counts["customers"],
        counts["sales"],
    )
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)


if __name__ == "__main__":
    main()
