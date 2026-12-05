from fastapi import Header, HTTPException
from firebase_admin import auth as fb_auth

from app.config import AUTH_ENABLED
from app.firebase_client import init_firebase


def current_user(authorization: str | None = Header(default=None)) -> dict:
    """Checks the Firebase login token the Flutter app sends in the Authorization header."""
    if not AUTH_ENABLED:
        return {"uid": "demo-shop", "email": "demo@kiranaos.local"}
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in first")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        init_firebase()
        return fb_auth.verify_id_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Session expired, please sign in again")
