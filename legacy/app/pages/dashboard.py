"""Comuna dashboard: shows all offices serving the commune."""
from __future__ import annotations

from typing import Any, Iterable

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.db.session import get_session
from app.models import Commune, Province, Representative
from app.models.base import OfficeCode
from app.pages.components import card, page
from app.security.age_gate import is_age_verified

OFFICE_ORDER: tuple[OfficeCode, str] = (
    (OfficeCode.GOBERNADOR_REGIONAL, "Gobernador/a Regional"),
    (OfficeCode.CONSEJERO_REGIONAL, "Consejeros/as Regionales"),
    (OfficeCode.SENADOR, "Senadores/as"),
    (OfficeCode.DIPUTADO, "Diputados/as"),
    (OfficeCode.ALCALDE, "Alcalde/sa"),
    (OfficeCode.CONCEJAL, "Concejales/as"),
)


def _group_by_office(reps: Iterable[Representative]) -> dict[OfficeCode, list[Representative]]:
    grouped: dict[OfficeCode, list[Representative]] = {code: [] for code, _ in OFFICE_ORDER}
    for r in reps:
        if r.office.code in grouped:
            grouped[r.office.code].append(r)
    return grouped


def _rep_card(r: Representative) -> str:
    party = r.party
    if party:
        party_html = f"<span class='tag-party' style='color:{party.color_hex}'>{party.abbreviation}</span>"
    else:
        party_html = "<span class='muted'>Independiente</span>"
    period = f"Período {r.period_start}"
    if r.period_end:
        period += f" – {r.period_end}"
    else:
        period += " – actual"
    return (
        "<div class='card'>"
        f"<h3><a href='/comuna/{r.commune.slug}/{r.office.code.value}/{r.id}'>{r.full_name}</a></h3>"
        f"<p class='muted'>{r.office.display_name} · {party_html}</p>"
        f"<p class='muted'>{period}</p>"
        "</div>"
    )


def dashboard_get(request: Request, slug: str, session: Session) -> HTMLResponse:
    settings = get_settings()
    if not is_age_verified(request, settings.app_secret):
        raise HTTPException(status_code=403, detail="age gate required")

    commune = session.scalar(
        select(Commune)
        .where(Commune.slug == slug)
        .options(
            selectinload(Commune.province).selectinload(Province.region)
        )
    )
    if commune is None:
        raise HTTPException(status_code=404, detail="Comuna no encontrada")

    stmt = (
        select(Representative)
        .where(Representative.commune_id == commune.id)
        .options(
            selectinload(Representative.office),
            selectinload(Representative.party),
            selectinload(Representative.commune),
        )
        .order_by(Representative.full_name)
    )
    reps = session.scalars(stmt).all()
    grouped = _group_by_office(reps)

    sections = []
    for code, label in OFFICE_ORDER:
        items = grouped[code]
        if not items:
            sections.append(
                f"<section class='office-section'>"
                f"<h2>{label}</h2>"
                f"<p class='muted'>No hay representantes en ejercicio para esta comuna.</p>"
                f"</section>"
            )
        else:
            cards = "".join(_rep_card(r) for r in items)
            sections.append(
                f"<section class='office-section'>"
                f"<h2>{label}</h2>"
                f"<div class='office-grid'>{cards}</div>"
                f"</section>"
            )

    header = (
        f"<header class='card'>"
        f"<h1>{commune.name}</h1>"
        f"<p class='muted'>{commune.province.region.name} · {commune.province.name}</p>"
        f"</header>"
    )
    body = header + "".join(sections)
    return HTMLResponse(page(f"{commune.name} · misrepresentantes.cl", body))


def register(app: Any) -> None:
    @app.get("/comuna/{slug}")
    def _dashboard(
        slug: str,
        request: Request,
        session: Session = Depends(get_session),
    ) -> HTMLResponse:
        return dashboard_get(request, slug, session)
