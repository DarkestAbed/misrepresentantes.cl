"""Age gate cookie tests."""
from __future__ import annotations

import time

from app.security.age_gate import (
    clear_age_cookie,
    is_age_verified,
    make_cookie_value,
    set_age_cookie,
    verify_cookie_value,
)


def test_make_and_verify_roundtrip():
    v = make_cookie_value("secret")
    assert verify_cookie_value(v, "secret") is True


def test_verify_rejects_wrong_secret():
    v = make_cookie_value("secret")
    assert verify_cookie_value(v, "other") is False


def test_verify_rejects_tampered():
    v = make_cookie_value("secret")
    parts = v.split(".")
    tampered = ".".join([parts[0], parts[1], "deadbeef"])
    assert verify_cookie_value(tampered, "secret") is False


def test_verify_rejects_malformed():
    assert verify_cookie_value(None, "secret") is False
    assert verify_cookie_value("", "secret") is False
    assert verify_cookie_value("garbage", "secret") is False
    assert verify_cookie_value("a.b.c", "secret") is False
    assert verify_cookie_value("wrongprefix.1.sig", "secret") is False


def test_verify_rejects_expired():
    v = make_cookie_value("secret", max_age_seconds=-10)
    assert verify_cookie_value(v, "secret") is False


def test_verify_rejects_non_integer_exp():
    import hmac as _hmac
    import hashlib as _hashlib
    payload = "age_ok.notanumber"
    sig = _hmac.new(b"secret", payload.encode(), _hashlib.sha256).hexdigest()
    assert verify_cookie_value(f"{payload}.{sig}", "secret") is False


def test_set_and_clear_cookie():
    from fastapi import Response

    resp = Response()
    set_age_cookie(resp, "secret")
    set_cookie = resp.headers.get("set-cookie", "")
    assert "misrepresentantes_age=" in set_cookie
    assert "HttpOnly" in set_cookie

    resp2 = Response()
    clear_age_cookie(resp2)
    assert "misrepresentantes_age=" in resp2.headers.get("set-cookie", "")


def test_is_age_verified_via_request():
    from fastapi import Request
    from starlette.datastructures import Headers

    secret = "secret"
    cookie_value = make_cookie_value(secret)

    class FakeRequest:
        def __init__(self, cookies: dict[str, str]) -> None:
            self.cookies = cookies

    req = FakeRequest({"misrepresentantes_age": cookie_value})
    assert is_age_verified(req, secret) is True  # type: ignore[arg-type]

    req2 = FakeRequest({})
    assert is_age_verified(req2, secret) is False  # type: ignore[arg-type]


def test_make_cookie_value_short_lived_expired():
    v = make_cookie_value("secret", max_age_seconds=0)
    time.sleep(1.1)
    assert verify_cookie_value(v, "secret") is False
