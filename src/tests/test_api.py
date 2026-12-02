"""Tests for API endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from starlette.requests import Request

from misrepresentantes.api.representatives import _request_ip, _store, _sweep


def test_health(seeded_client: TestClient) -> None:
    from misrepresentantes.ingest.verify import expected_data_version

    response = seeded_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "data_version": expected_data_version()}


def test_health_fails_without_data(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["status"] == "error"
    assert "load-data" in response.json()["detail"]


def test_health_fails_on_stale_data(seeded_engine: Engine, seeded_client: TestClient) -> None:
    from sqlmodel import Session, select

    from misrepresentantes.models import DataRelease

    with Session(seeded_engine) as session:
        release = session.scalar(select(DataRelease))
        assert release is not None
        release.version = "000000000000"
        session.commit()

    response = seeded_client.get("/health")
    assert response.status_code == 503
    assert "000000000000" in response.json()["detail"]


def test_search_communes(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/comunas?q=santiago")
    assert response.status_code == 200
    data = response.json()
    assert any(item["slug"] == "santiago" for item in data)


def test_search_communes_empty(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/comunas?q=xyznonexistent")
    assert response.status_code == 200
    assert response.json() == []


def test_list_representatives_by_commune(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/comunas/santiago/representantes")
    assert response.status_code == 200
    data = response.json()
    assert len(data) > 0
    rep = data[0]
    assert "full_name" in rep
    assert "email" in rep
    assert "office" in rep
    assert "term" in rep


def test_list_representatives_commune_not_found(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/comunas/noexiste/representantes")
    assert response.status_code == 404
    assert "Comuna no encontrada" in response.json()["detail"]


def test_rate_limiting(seeded_client: TestClient) -> None:
    # Settings override uses a high limit, so this should not trigger.
    for _ in range(10):
        response = seeded_client.get("/api/comunas/santiago/representantes")
        assert response.status_code == 200


def test_search_communes_rate_limited(seeded_client: TestClient) -> None:
    # Same high-limit override applies to /api/comunas.
    for _ in range(10):
        response = seeded_client.get("/api/comunas?q=san")
        assert response.status_code == 200


def test_rate_limit_returns_429_with_retry_after(
    seeded_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from misrepresentantes.api import representatives as rep_module
    from misrepresentantes.config import Settings

    low_limit_settings = Settings(
        _env_file=None,
        database_url="sqlite:///:memory:",
        app_secret="test-secret",
        env="local",
        rate_limit_per_minute=2,
    )
    monkeypatch.setattr(rep_module, "get_settings", lambda: low_limit_settings)
    rep_module._store.clear()
    try:
        for _ in range(2):
            response = seeded_client.get("/api/comunas/santiago/representantes")
            assert response.status_code == 200

        response = seeded_client.get("/api/comunas/santiago/representantes")
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "60"
    finally:
        # Don't leak the blocked-window entries into other tests.
        rep_module._store.clear()


def _request(peer: str, forwarded: str | None) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


@pytest.mark.parametrize(
    ("hops", "forwarded", "expected"),
    [
        # No trusted proxy: the header is ignored entirely.
        (0, "1.2.3.4", "10.0.0.1"),
        # One proxy: its appended entry (rightmost) is the client; a spoofed
        # value the client sent sits further left and is ignored.
        (1, "1.2.3.4, 203.0.113.7", "203.0.113.7"),
        (1, "203.0.113.7", "203.0.113.7"),
        (2, "1.2.3.4, 203.0.113.7, 10.1.1.1", "203.0.113.7"),
        # Fewer entries than trusted proxies: fall back to the socket peer.
        (2, "203.0.113.7", "10.0.0.1"),
        (1, None, "10.0.0.1"),
    ],
)
def test_request_ip(hops: int, forwarded: str | None, expected: str) -> None:
    assert _request_ip(_request("10.0.0.1", forwarded), hops) == expected


def test_sweep_drops_idle_ips() -> None:
    _store.clear()
    _store["idle"] = [0.0]
    _store["active"] = [100.0]
    _store["empty"] = []
    _sweep(now=130.0)
    assert set(_store) == {"active"}
    _store.clear()
