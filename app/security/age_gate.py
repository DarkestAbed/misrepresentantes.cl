"""HMAC-signed cookie used to gate the +18 platform.

The cookie is `age_ok.<exp>.<sig>`. `exp` is a unix timestamp; `sig` is HMAC-SHA256
over `age_ok.<exp>` using APP_SECRET. Any tampering invalidates the signature.
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Final

from fastapi import Request, Response

COOKIE_NAME: Final = "misrepresentantes_age"
COOKIE_MAX_AGE_SECONDS: Final = 60 * 60 * 24 * 30  # 30 days


def _sign(payload: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def make_cookie_value(secret: str, max_age_seconds: int = COOKIE_MAX_AGE_SECONDS) -> str:
    exp = int(time.time()) + max_age_seconds
    payload = f"age_ok.{exp}"
    sig = _sign(payload, secret)
    return f"{payload}.{sig}"


def verify_cookie_value(value: str | None, secret: str) -> bool:
    if not value:
        return False
    parts = value.split(".")
    if len(parts) != 3 or parts[0] != "age_ok":
        return False
    payload = f"{parts[0]}.{parts[1]}"
    sig = _sign(payload, secret)
    if not hmac.compare_digest(sig, parts[2]):
        return False
    try:
        exp = int(parts[1])
    except ValueError:
        return False
    return exp >= int(time.time())


def set_age_cookie(response: Response, secret: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=make_cookie_value(secret),
        max_age=COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,  # set True behind HTTPS in production
        path="/",
    )


def clear_age_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def is_age_verified(request: Request, secret: str) -> bool:
    return verify_cookie_value(request.cookies.get(COOKIE_NAME), secret)
