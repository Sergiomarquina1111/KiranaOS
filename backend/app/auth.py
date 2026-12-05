import logging

from fastapi import Header, HTTPException
from firebase_admin import auth as fb_auth

from app import config
from app.firebase_client import init_firebase

logger = logging.getLogger(__name__)
_DEV_WARNING_EMITTED = False


def current_user(
    authorization: str | None = Header(default=None),
    x_dev_uid: str | None = Header(default=None),
) -> dict:
    """Checks Firebase ID token, or dev demo uid ONLY when AUTH_MODE=dev is explicitly enabled."""
    global _DEV_WARNING_EMITTED

    if config.AUTH_MODE == "dev":
        if not _DEV_WARNING_EMITTED:
            logger.warning(
                "SECURITY WARNING: AUTH_MODE=dev is active (DEMO-ONLY fixed shop mode). "
                "Do NOT enable AUTH_MODE=dev in production."
            )
            _DEV_WARNING_EMITTED = True
        uid = (x_dev_uid or "").strip() or config.DEMO_SHOP_UID
        return {"uid": uid, "email": f"{uid}@dev.kiranaos.local", "auth_mode": "dev"}

    if not config.AUTH_ENABLED:
        return {"uid": config.DEMO_SHOP_UID, "email": "demo@kiranaos.local", "auth_mode": "disabled"}

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in first")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        init_firebase()
        return fb_auth.verify_id_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Session expired, please sign in again")
