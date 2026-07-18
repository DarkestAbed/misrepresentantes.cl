"""Tests for /api/health, /api/comunas, /api/representatives."""
from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    Commune,
    Initiative,
    Office,
    Party,
    Representative,
    RepresentativeContact,
)


def test_healthz(client: TestClient):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_readyz(client: TestClient):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json()["db"] == "ok"


def test_list_comunas_empty(client: TestClient):
    r = client.get("/api/comunas", params={"q": "nun"})
    assert r.status_code == 200
    assert r.json() == []


def test_list_comunas_with_data(client: TestClient, session: Session):
    session.add(Commune(name="Ñuñoa", slug="nunoa", province_id=1))
    session.add(Commune(name="Maipú", slug="maipu", province_id=1))
    session.commit()
    r = client.get("/api/comunas", params={"q": "nun"})
    assert r.status_code == 200
    data = r.json()
    assert any(c["slug"] == "nunoa" for c in data)


def test_list_comunas_q_too_short(client: TestClient):
    r = client.get("/api/comunas", params={"q": ""})
    assert r.status_code == 422


def test_list_comunas_no_q_returns_all(client: TestClient, session: Session):
    session.add(Commune(name="Ñuñoa", slug="nunoa", province_id=1))
    session.add(Commune(name="Maipú", slug="maipu", province_id=1))
    session.commit()
    r = client.get("/api/comunas")
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 2


def test_list_by_commune_404(client: TestClient):
    r = client.get("/api/comunas/missing/representatives")
    assert r.status_code == 404


def test_list_by_commune_returns_reps(client: TestClient, session: Session):
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(
        full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1)
    )
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get("/api/comunas/nunoa/representatives")
    assert r.status_code == 200
    assert r.json()[0]["full_name"] == "X"


def test_list_by_commune_filtered_by_office(client: TestClient, session: Session):
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    alcalde = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    concejal = Office(code="CONCEJAL", display_name="Concejal/a", level="COMUNAL")
    session.add_all(
        [
            commune,
            alcalde,
            concejal,
            Representative(full_name="A", commune=commune, office=alcalde, period_start=date(2024, 1, 1)),
            Representative(full_name="B", commune=commune, office=concejal, period_start=date(2024, 1, 1)),
        ]
    )
    session.commit()
    r = client.get("/api/comunas/nunoa/representatives", params={"office": "ALCALDE"})
    assert r.status_code == 200
    names = [x["full_name"] for x in r.json()]
    assert names == ["A"]


def test_get_representative_detail(client: TestClient, session: Session):
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(
        full_name="Detail Rep", commune=commune, office=office, period_start=date(2024, 1, 1)
    )
    session.add_all([commune, office, rep])
    session.flush()
    session.add(RepresentativeContact(representative_id=rep.id, kind="EMAIL_PRIMARY", value="a@b.c"))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}")
    assert r.status_code == 200
    body = r.json()
    assert body["full_name"] == "Detail Rep"
    assert body["contacts"][0]["value"] == "a@b.c"


def test_get_representative_404(client: TestClient):
    r = client.get("/api/representatives/99999")
    assert r.status_code == 404


def test_get_representative_detail_with_party(client: TestClient, session: Session):
    """Party in the response should be a serialized object, not null."""
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    party = Party(name="X", abbreviation="XX", color_hex="#abcdef", ideology_lean="x")
    rep = Representative(
        full_name="Partidario Rep", commune=commune, office=office, party=party,
        period_start=date(2024, 1, 1),
    )
    session.add_all([commune, office, party, rep])
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}")
    assert r.status_code == 200
    body = r.json()
    assert body["party"] is not None
    assert body["party"]["abbreviation"] == "XX"
    assert body["party"]["color_hex"] == "#abcdef"


def test_get_representative_votes_empty(client: TestClient, session: Session):
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/votes")
    assert r.status_code == 200
    assert r.json() == []


def test_get_representative_votes_404(client: TestClient):
    r = client.get("/api/representatives/99999/votes")
    assert r.status_code == 404


def test_get_representative_votes_with_data(client: TestClient, session: Session):
    from app.models import RollCall, Vote

    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="DIPUTADO", display_name="Diputado/a", level="NACIONAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    rc = RollCall(chamber="CAMARA", date=date(2024, 5, 1), title="Ley X", matter="X", result="APROBADO")
    session.add(rc)
    session.flush()
    session.add(Vote(roll_call_id=rc.id, representative_id=rep.id, position="AFIRMATIVO"))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/votes")
    assert r.status_code == 200
    assert r.json()[0]["position"] == "AFIRMATIVO"
    assert r.json()[0]["roll_call_chamber"] == "CAMARA"


def test_get_representative_initiatives(client: TestClient, session: Session):
    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(Initiative(representative_id=rep.id, kind="PROYECTO_LEY", title="t", summary="s", filed_at=date(2024, 1, 1), status="EN_TRAMITE"))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/initiatives")
    assert r.status_code == 200
    assert r.json()[0]["title"] == "t"


def test_get_representative_initiatives_404(client: TestClient):
    r = client.get("/api/representatives/99999/initiatives")
    assert r.status_code == 404


def test_get_representative_attendance(client: TestClient, session: Session):
    from app.models import AttendanceSummary

    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(AttendanceSummary(representative_id=rep.id, period="2024", total_sessions=10, attended=8))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/attendance")
    assert r.status_code == 200
    assert r.json()[0]["attended"] == 8


def test_get_representative_attendance_404(client: TestClient):
    r = client.get("/api/representatives/99999/attendance")
    assert r.status_code == 404


def test_get_representative_summary(client: TestClient, session: Session):
    from app.models import WorkSummary

    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(WorkSummary(representative_id=rep.id, period="2024", theme="SALUD", text="x"))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/summary")
    assert r.status_code == 200
    assert r.json()[0]["text"] == "x"


def test_get_representative_summary_404(client: TestClient):
    r = client.get("/api/representatives/99999/summary")
    assert r.status_code == 404


def test_get_representative_facts(client: TestClient, session: Session):
    from app.models import Fact

    commune = Commune(name="Ñuñoa", slug="nunoa", province_id=1)
    office = Office(code="ALCALDE", display_name="Alcalde/sa", level="COMUNAL")
    rep = Representative(full_name="X", commune=commune, office=office, period_start=date(2024, 1, 1))
    session.add_all([commune, office, rep])
    session.flush()
    session.add(Fact(representative_id=rep.id, claim="x", verified=True))
    session.commit()
    r = client.get(f"/api/representatives/{rep.id}/facts")
    assert r.status_code == 200
    assert r.json()[0]["verified"] is True


def test_get_representative_facts_404(client: TestClient):
    r = client.get("/api/representatives/99999/facts")
    assert r.status_code == 404
