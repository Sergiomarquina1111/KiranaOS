"""Single-use HMAC confirmation tokens bound to uid, action_id, and payload hash (5-min TTL)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from typing import Any

from fastapi import HTTPException

from app import config
from app.core.tenancy import ShopStore

TOKEN_TTL_SECONDS = 300


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("ascii"))


def hash_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def issue_confirmation_token(
    uid: str,
    action_id: str,
    action_type: str,
    payload: dict[str, Any],
    ttl_seconds: int = TOKEN_TTL_SECONDS,
    now_ts: int | None = None,
    secret: str | None = None,
) -> tuple[str, int]:
    issued_at = int(now_ts if now_ts is not None else time.time())
    expires_at = issued_at + ttl_seconds
    claims = {
        "action_id": action_id,
        "uid": uid,
        "action_type": action_type,
        "payload_hash": hash_payload(payload),
        "iat": issued_at,
        "exp": expires_at,
        "nonce": uuid.uuid4().hex[:24],
    }
    raw_claims = json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
    body = _b64u_encode(raw_claims)
    key = (secret or config.AGENT_CONFIRM_SECRET).encode("utf-8")
    sig = hmac.new(key, body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64u_encode(sig)}", expires_at


def verify_confirmation_token(
    token: str,
    uid: str,
    action_id: str,
    stored_action: dict[str, Any],
    now_ts: int | None = None,
    secret: str | None = None,
) -> dict[str, Any]:
    if not token or "." not in token:
        raise HTTPException(status_code=403, detail="Invalid or missing confirmation token")

    try:
        body, sig_b64 = token.split(".", 1)
        key = (secret or config.AGENT_CONFIRM_SECRET).encode("utf-8")
        expected_sig = hmac.new(key, body.encode("ascii"), hashlib.sha256).digest()
        actual_sig = _b64u_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise HTTPException(status_code=403, detail="Invalid confirmation token signature")
        claims = json.loads(_b64u_decode(body).decode("utf-8"))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=403, detail="Malformed confirmation token")

    if claims.get("uid") != uid:
        raise HTTPException(status_code=403, detail="Confirmation token does not belong to this shop")
    if claims.get("action_id") != action_id:
        raise HTTPException(status_code=403, detail="Confirmation token does not match action")

    current_time = int(now_ts if now_ts is not None else time.time())
    if current_time > int(claims.get("exp", 0)):
        raise HTTPException(status_code=403, detail="Confirmation token expired")

    expected_hash = hash_payload(stored_action.get("payload", {}))
    if not hmac.compare_digest(str(claims.get("payload_hash", "")), expected_hash):
        raise HTTPException(status_code=403, detail="Action payload hash mismatch")

    return claims


def confirm_and_execute_action(
    store: ShopStore,
    action_id: str,
    confirmation_token: str,
    now_ts: int | None = None,
) -> dict[str, Any]:
    action = store.get_agent_action(action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Action not found for this shop")

    claims = verify_confirmation_token(
        token=confirmation_token,
        uid=store.uid,
        action_id=action_id,
        stored_action=action,
        now_ts=now_ts,
    )
    return store.execute_agent_action(action_id=action_id, nonce=claims["nonce"])
