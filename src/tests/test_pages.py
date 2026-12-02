"""Tests for HTML pages."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine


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


def test_search_page_escapes_html_in_query(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/buscar", params={"q": "<script>alert(1)</script>"})
    assert response.status_code == 200
    assert "&lt;script&gt;" in response.text
    assert "<script>alert" not in response.text


def test_rep_without_term_shows_no_informado(
    seeded_engine: Engine, seeded_client: TestClient
) -> None:
    from sqlmodel import Session, select

    from misrepresentantes.models import Commune, Office, Representative

    with Session(seeded_engine) as session:
        commune = session.scalar(select(Commune).where(Commune.slug == "santiago"))
        office = session.scalar(select(Office).where(Office.code == "CONCEJAL"))
        assert commune is not None and office is not None
        session.add(
            Representative(
                full_name="Sin Mandato Prueba",
                email="sin.mandato@ejemplo.cl",
                commune_id=commune.id,
                office_id=office.id,
            )
        )
        session.commit()

    response = seeded_client.get("/comuna/santiago")
    assert response.status_code == 200
    assert "No informado" in response.text


def test_commune_detail_page_not_found(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/noexiste")
    assert response.status_code == 404
    assert "Comuna no encontrada" in response.text


def test_commune_detail_page_accordion(seeded_client: TestClient) -> None:
    response = seeded_client.get("/comuna/santiago")
    assert response.status_code == 200
    text = response.text

    expected_groups = [
        ("Comuna: alcalde y concejales", "comuna"),
        ("Región: gobernador y consejeros regionales", "region"),
        ("Diputados y diputadas", "diputados"),
        ("Senadoras y senadores", "senadores"),
    ]

    for title, group_id in expected_groups:
        assert f"id='trigger-{group_id}'" in text
        assert f"aria-controls='panel-{group_id}'" in text
        assert f"id='panel-{group_id}'" in text
        assert title in text

    assert "class='accordion-trigger'" in text
    assert "class='accordion-panel'" in text
    assert "aria-expanded='false'" in text
    assert "document.body.classList.add('has-js')" in text
