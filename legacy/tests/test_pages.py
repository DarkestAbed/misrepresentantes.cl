"""Tests for the home, dashboard, and detail page handlers."""
from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    AttendanceSummary,
    Commune,
    Fact,
    Initiative,
    Office,
    Pact,
    Party,
    Province,
    Region,
    Representative,
    RepresentativeContact,
    RollCall,
    SocialAccount,
    Vote,
    WorkSummary,
)
from app.security.age_gate import COOKIE_NAME, make_cookie_value
from app.models.base import OfficeCode


def _cookie() -> dict[str, str]:
    from app.config import get_settings
    return {COOKIE_NAME: make_cookie_value(get_settings().app_secret)}


@pytest.fixture
def geo(session: Session) -> Province:
    region = Region(name="Metropolitana", roman_numeral="RM")
    province = Province(name="Santiago", region=region)
    session.add_all([region, province])
    session.commit()
    return province


def _commune(geo: Province) -> Commune:
    return Commune(name="Ñuñoa", slug="nunoa", province_id=geo.id)


def _office(code: str = "ALCALDE") -> Office:
    return Office(code=code, display_name=code.title(), level="COMUNAL" if code in ("ALCALDE", "CONCEJAL") else "NACIONAL")


def test_home_redirects_to_age_gate_when_no_cookie(client: TestClient):
    r = client.get("/")
    assert r.status_code == 200
    assert "age-gate" in r.text


def test_home_shows_comuna_input_with_cookie(client: TestClient):
    r = client.get("/", cookies=_cookie())
    assert r.status_code == 200
    assert "comuna-input" in r.text


def test_age_gate_sets_cookie_and_redirects(client: TestClient):
    r = client.post("/age-gate", data={"next": "/comuna/nunoa"}, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/comuna/nunoa"
    assert COOKIE_NAME in r.headers.get("set-cookie", "")


def test_age_gate_defaults_to_home(client: TestClient):
    r = client.post("/age-gate", data={"confirm": "1"}, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/"


def test_age_gate_rejects_external_next(client: TestClient):
    r = client.post("/age-gate", data={"next": "https://evil.com"}, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/"


def test_dashboard_requires_age_gate(client: TestClient):
    r = client.get("/comuna/nunoa")
    assert r.status_code == 403


def test_dashboard_404(client: TestClient, geo: Province):
    r = client.get("/comuna/missing", cookies=_cookie())
    assert r.status_code == 404


def test_dashboard_renders(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Test Rep", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert r.status_code == 200
    assert "Test Rep" in r.text
    assert "Gobernador/a Regional" in r.text


def test_dashboard_includes_office_sections(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office("DIPUTADO")
    rep = Representative(full_name="Diputada X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert "Diputados/as" in r.text
    assert "Diputada X" in r.text


def test_dashboard_no_reps_message(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    session.add(commune)
    session.commit()
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert "No hay representantes" in r.text


def test_dashboard_rep_with_end_date_and_no_party(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(
        full_name="Ex Rep",
        commune=commune,
        office=office,
        period_start=date(2016, 1, 1),
        period_end=date(2020, 1, 1),
    )
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert "Ex Rep" in r.text
    assert "Independiente" in r.text
    assert "2016-01-01" in r.text
    assert "2020-01-01" in r.text


def test_detail_default_tab(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(
        full_name="Detail", commune=commune, office=office,
        period_start=date(2024, 1, 1), bio_summary="Bio text",
    )
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}", cookies=_cookie())
    assert r.status_code == 200
    assert "Detail" in r.text
    assert "Bio text" in r.text


def test_detail_contacto_tab(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(RepresentativeContact(representative_id=rep.id, kind="EMAIL_PRIMARY", value="x@y.z"))
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "x@y.z" in r.text


def test_detail_votaciones_tab_empty(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/votaciones", cookies=_cookie())
    assert "Sin votaciones" in r.text


def test_detail_iniciativas_tab_empty(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/iniciativas", cookies=_cookie())
    assert "Sin iniciativas" in r.text


def test_detail_asistencia_tab_empty(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/asistencia", cookies=_cookie())
    assert "Sin resumen de asistencia" in r.text


def test_detail_resumen_tab_empty(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/resumen", cookies=_cookie())
    assert "Sin resumen" in r.text


def test_detail_hechos_tab_empty(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/hechos", cookies=_cookie())
    assert "Sin hechos" in r.text


def test_detail_invalid_office_code(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/INVALID/{rep.id}", cookies=_cookie())
    assert r.status_code == 400


def test_detail_404_mismatched_slug(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/maipu/ALCALDE/{rep.id}", cookies=_cookie())
    assert r.status_code == 404


def test_detail_404_unknown_rep(client: TestClient, geo: Province):
    r = client.get("/comuna/nunoa/ALCALDE/99999", cookies=_cookie())
    assert r.status_code == 404


def test_detail_requires_age_gate(client: TestClient):
    r = client.get("/comuna/nunoa/ALCALDE/1")
    assert r.status_code == 403


def test_dashboard_requires_age_gate_no_cookie(client: TestClient):
    r = client.get("/comuna/nunoa")
    assert r.status_code == 403


def test_detail_general_shows_party_pact_period(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    party = Party(name="IND", abbreviation="IND", color_hex="#000000", ideology_lean="independiente")
    pact = Pact(name="Pacto X", election_year=2024)
    rep = Representative(
        full_name="Detail",
        commune=commune,
        office=office,
        party=party,
        pact=pact,
        period_start=date(2024, 1, 1),
        period_end=date(2028, 1, 1),
    )
    session.add_all([commune, office, party, pact, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}", cookies=_cookie())
    assert "IND" in r.text
    assert "Pacto X" in r.text
    assert "2024-01-01" in r.text


def test_detail_general_no_party_no_pact(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}", cookies=_cookie())
    assert "actual" in r.text
    # No party / no pact means those sections should not be present.
    assert "Partido" not in r.text
    assert "Pacto" not in r.text


def test_detail_contacto_full(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add_all(
        [
            RepresentativeContact(representative_id=rep.id, kind="EMAIL_PRIMARY", value="a@b.c", is_verified=True),
            RepresentativeContact(representative_id=rep.id, kind="PHONE", value="+56 2 1111 1111"),
            RepresentativeContact(representative_id=rep.id, kind="WEBSITE", value="https://x.cl"),
            SocialAccount(representative_id=rep.id, platform="TWITTER", handle="x", url="https://twitter.com/x"),
        ]
    )
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "a@b.c" in r.text
    assert "+56 2 1111 1111" in r.text
    assert "https://x.cl" in r.text
    assert "TWITTER" in r.text


def test_detail_contacto_no_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "Sin información de contacto" in r.text


def test_detail_contacto_only_contacts_no_social(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(RepresentativeContact(representative_id=rep.id, kind="EMAIL_PRIMARY", value="a@b.c"))
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "a@b.c" in r.text
    assert "Redes sociales" not in r.text


def test_detail_contacto_only_social_no_contacts(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(SocialAccount(representative_id=rep.id, platform="TWITTER", handle="x", url="https://twitter.com/x"))
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "TWITTER" in r.text
    assert "Verificado" not in r.text  # contacts table absent


def test_detail_contacto_other_kind_passthrough(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add_all(
        [
            RepresentativeContact(representative_id=rep.id, kind="PHONE", value="12345"),
            RepresentativeContact(representative_id=rep.id, kind="EMAIL_INSTITUCIONAL", value="x@y.z", is_verified=True),
            RepresentativeContact(representative_id=rep.id, kind="WEBSITE", value="https://x.cl", is_verified=False),
        ]
    )
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/contacto", cookies=_cookie())
    assert "12345" in r.text
    assert "x@y.z" in r.text
    assert "https://x.cl" in r.text


def test_detail_votaciones_with_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    rc = RollCall(chamber="CAMARA", date=date(2024, 5, 1), title="Ley X", matter="X", result="APROBADO")
    session.add(rc)
    session.flush()
    session.add(Vote(roll_call_id=rc.id, representative_id=rep.id, position="AFIRMATIVO"))
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/votaciones", cookies=_cookie())
    assert "Ley X" in r.text


def test_detail_iniciativas_with_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(
        Initiative(
            representative_id=rep.id, kind="PROYECTO_LEY", title="Mi ley",
            summary="resumen", filed_at=date(2024, 3, 1), status="EN_TRAMITE", url="https://x.cl",
        )
    )
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/iniciativas", cookies=_cookie())
    assert "Mi ley" in r.text
    assert "Enlace" in r.text


def test_detail_asistencia_with_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(
        AttendanceSummary(
            representative_id=rep.id, period="2024",
            total_sessions=10, attended=8, justified_absence=1, unjustified_absence=1,
        )
    )
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/asistencia", cookies=_cookie())
    assert "2024" in r.text
    assert "80%" in r.text


def test_detail_resumen_with_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(WorkSummary(representative_id=rep.id, period="2024", theme="SALUD", text="Avances en salud"))
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/resumen", cookies=_cookie())
    assert "SALUD" in r.text
    assert "Avances en salud" in r.text


def test_detail_hechos_with_data(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add_all(
        [
            Fact(representative_id=rep.id, claim="Hecho verificado", verified=True, source_url="https://x.cl"),
            Fact(representative_id=rep.id, claim="Hecho sin verificar", verified=False),
        ]
    )
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/hechos", cookies=_cookie())
    assert "Hecho verificado" in r.text
    assert "Hecho sin verificar" in r.text
    assert "Fuente" in r.text


def test_detail_unknown_tab_falls_back_to_general(client: TestClient, session: Session, geo: Province):
    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Detail", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/comuna/nunoa/ALCALDE/{rep.id}/badt", cookies=_cookie())
    assert r.status_code == 200
    assert "Detail" in r.text


def test_dashboard_rep_with_party_renders_tag(client: TestClient, session: Session, geo: Province):
    """A rep with a non-null party should render the party abbreviation tag (not 'Independiente')."""
    from app.models import Party
    from app.models.base import OfficeCode

    commune = _commune(geo)
    office = _office()
    party = Party(name="P", abbreviation="PXX", color_hex="#112233", ideology_lean="x")
    rep = Representative(
        full_name="Partidario", commune=commune, office=office, party=party,
        period_start=date(2024, 1, 1),
    )
    session.add_all([commune, office, party, rep])
    session.commit()
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert r.status_code == 200
    assert "PXX" in r.text
    assert "Independiente" not in r.text


def test_dashboard_filters_reps_with_unknown_office_code(
    client: TestClient, session: Session, geo: Province, monkeypatch
):
    """A rep whose office code is not in OFFICE_ORDER should be silently filtered out.

    Covers the `if r.office.code in grouped` False branch in _group_by_office.
    """
    from app.pages import dashboard as dashboard_mod

    commune = _commune(geo)
    office = _office()
    rep = Representative(full_name="Excluded", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()

    # Temporarily remove the ALCALDE entry from OFFICE_ORDER so this rep's code
    # is not in the grouped dict, exercising the False branch.
    monkeypatch.setattr(
        dashboard_mod,
        "OFFICE_ORDER",
        tuple(o for o in dashboard_mod.OFFICE_ORDER if o[0] != OfficeCode.ALCALDE),
    )
    r = client.get("/comuna/nunoa", cookies=_cookie())
    assert r.status_code == 200
    assert "Excluded" not in r.text
    assert "No hay representantes" in r.text
