from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException, status


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$16384$8$1$" + _b64(salt) + "$" + _b64(digest)


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt_b64, digest_b64 = encoded.split("$")
        if algorithm != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=_unb64(salt_b64), n=int(n), r=int(r), p=int(p)
        )
        return hmac.compare_digest(actual, _unb64(digest_b64))
    except (ValueError, TypeError):
        return False


def issue_session(user_id: str, secret: str, ttl_seconds: int) -> str:
    body = json.dumps({"sub": user_id, "exp": int(time.time()) + ttl_seconds}, separators=(",", ":"))
    encoded = _b64(body.encode("utf-8"))
    signature = hmac.new(secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    return encoded + "." + _b64(signature)


def read_session(token: str, secret: str) -> str:
    try:
        encoded, supplied = token.split(".", 1)
        expected = hmac.new(secret.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _unb64(supplied)):
            raise ValueError("invalid signature")
        claims = json.loads(_unb64(encoded))
        if int(claims["exp"]) <= int(time.time()) or not isinstance(claims["sub"], str):
            raise ValueError("expired or invalid token")
        return claims["sub"]
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
