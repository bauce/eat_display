"""Password hashing, signed session cookies, and admin authentication helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import Cookie, HTTPException, status

SESSION_COOKIE_NAME = "eat_admin_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600


def hash_password(password: str) -> str:
    """Hash a plaintext password using scrypt with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash."""
    try:
        scheme, salt, expected_hex = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(derived.hex(), expected_hex)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_session_token(username: str, display_name: str, secret: str) -> str:
    """Create an HMAC-SHA256 signed session token valid for 7 days."""
    payload = {
        "u": username,
        "d": display_name,
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    encoded = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def decode_session_token(token: str, secret: str) -> dict[str, Any] | None:
    """Validate and decode a signed session token, returning payload or None."""
    if not token or "." not in token:
        return None
    try:
        encoded, sig_part = token.split(".", 1)
        expected_sig = hmac.new(
            secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url_encode(expected_sig), sig_part):
            return None
        payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def require_admin_from_cookie(
    session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> dict[str, Any]:
    """FastAPI dependency that validates the admin session cookie against DB accounts."""
    from backend.services import get_admin_accounts, get_session_secret

    if not session_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或登录已过期，请重新登录",
        )
    secret = get_session_secret()
    payload = decode_session_token(session_token, secret)
    if not payload or not payload.get("u"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录凭证无效或已过期，请重新登录",
        )

    username = payload["u"]
    accounts = get_admin_accounts()
    matched = next((acc for acc in accounts if acc.get("username") == username), None)
    if not matched:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="管理员账号不存在或已被移除",
        )
    return {
        "username": matched["username"],
        "display_name": matched.get("display_name") or matched["username"],
        "role": matched.get("role", "admin"),
        "is_default_password": bool(matched.get("is_default_password", False)),
    }
