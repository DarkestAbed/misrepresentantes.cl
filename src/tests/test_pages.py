"""Tests for HTML pages."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_home_page(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Mis Representantes" in response.text
    assert "Busca tus representantes" in response.text
    assert "id='autocomplete'" in response.text
    assert "data-autocomplete-url='/api/comunas'" in response.text
    assert "autocomplete-item" in response.text
    assert "id='theme-toggle'" in response.text
    assert "misrep-theme" in response.text


def test_search_commune_page_single_result(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/buscar?q=santiago", follow_redirects=False)
    assert response.status_code in (200, 302)


def test_search_commune_page_multiple_results(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/buscar?q=san")
    assert response.status_code == 200
    assert "Selecciona una comuna" in response.text or "Resultados para san" in response.text
    assert "id='autocomplete'" in response.text
    assert "id='theme-toggle'" in response.text


def test_commune_detail_page(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/santiago")
    assert response.status_code == 200
    assert "Representantes de Santiago" in response.text
    assert "mailto:" in response.text
    assert "id='autocomplete'" in response.text
    assert "id='theme-toggle'" in response.text


def test_commune_detail_page_not_found(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/noexiste")
    assert response.status_code == 404
    assert "Comuna no encontrada" in response.text
