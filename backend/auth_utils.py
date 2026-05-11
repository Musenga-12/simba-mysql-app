import base64
import hashlib
import hmac
import json
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from db import fetch_one


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000)
    return f"pbkdf2_sha256$120000${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
        return hmac.compare_digest(digest.hex(), expected)
    except Exception:
        return False


def _secret() -> bytes:
    return os.environ.get("AUTH_SECRET", "dev-only-change-this-secret").encode()


def create_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": int((datetime.now(timezone.utc) + timedelta(days=7)).timestamp()),
        "nonce": uuid.uuid4().hex,
    }
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    signature = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def decode_token(token: str) -> dict:
    try:
        body, signature = token.split(".", 1)
        expected = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Bad signature")
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        if int(payload["exp"]) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Expired")
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Unauthorized")


def get_user_from_token(token: str):
    payload = decode_token(token)
    user = fetch_one(
        """
        SELECT id, email, full_name, role, phone, address, city, created_at
        FROM users
        WHERE id = %s
        """,
        (payload["sub"],),
    )
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return normalize_user(user)


def get_bearer_user(authorization: str | None):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization header")
    return get_user_from_token(authorization[7:].strip())


def normalize_user(user: dict):
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user.get("full_name") or "",
        "role": user.get("role") or "buyer",
        "phone": user.get("phone") or "",
        "address": user.get("address") or "",
        "city": user.get("city") or "Kigali",
        "created_at": user.get("created_at"),
    }
