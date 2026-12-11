from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request

from app.db.database import DatabaseManager, get_db

SESSION_COOKIE_NAME = "sales_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600  # 7 days
PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_str, salt, hash_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(data + pad)


def get_auth_secret(db: DatabaseManager) -> str:
    env_secret = os.environ.get("SALES_APP_SECRET_KEY")
    if env_secret:
        return env_secret
    with db.connection() as conn:
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'auth_secret_key'"
        ).fetchone()
        if row and row["value"]:
            return str(row["value"])
    new_secret = secrets.token_hex(32)
    with db.transaction() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('auth_secret_key', ?)",
            (new_secret,),
        )
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'auth_secret_key'"
        ).fetchone()
        return str(row["value"]) if row else new_secret


def create_session_token(db: DatabaseManager, user: dict[str, Any]) -> str:
    payload = {
        "uid": int(user["id"]),
        "u": str(user["username"]),
        "r": str(user["role"]),
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    body = _b64url_encode(raw)
    secret = get_auth_secret(db).encode("utf-8")
    sig = _b64url_encode(hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def decode_session_token(db: DatabaseManager, token: str) -> dict[str, Any] | None:
    try:
        body, sig = token.split(".", 1)
        secret = get_auth_secret(db).encode("utf-8")
        expected = _b64url_encode(
            hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def _extract_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


def get_optional_user(request: Request) -> dict[str, Any] | None:
    token = _extract_token(request)
    if not token:
        return None
    db = get_db()
    payload = decode_session_token(db, token)
    if not payload:
        return None
    with db.connection() as conn:
        row = conn.execute(
            """
            SELECT id, username, full_name, email, phone, role, is_active, last_login_at, created_at, updated_at
            FROM users WHERE id = ?
            """,
            (int(payload["uid"]),),
        ).fetchone()
        if not row or int(row["is_active"]) != 1:
            return None
        return dict(row)


def require_user(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập để sử dụng hệ thống.",
        )
    return user


def require_admin(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Chỉ Quản trị viên mới có quyền thực hiện chức năng này.",
        )
    return user
