"""Tests for API endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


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
