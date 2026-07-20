"""Public HTML pages."""

from __future__ import annotations

import unicodedata
from html import escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session, selectinload
from sqlmodel import select

from misrepresentantes.db import get_session
from misrepresentantes.models import Commune, Province, Representative
from misrepresentantes.pages.components import (
    accordion_script,
    group_section,
    page,
    representative_card,
    search_autocomplete_script,
    search_input,
    suggestion_link,
)

router = APIRouter(tags=["pages"])


SOCIAL_LABELS: dict[str, str] = {
    "x": "X (Twitter)",
    "twitter": "X (Twitter)",
    "instagram": "Instagram",
    "facebook": "Facebook",
    "linkedin": "LinkedIn",
    "web": "Página oficial",
    "website": "Página oficial",
}


def _normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    ).lower()


def _social_label(platform: str) -> str:
    return SOCIAL_LABELS.get(platform.lower(), platform.capitalize())


@router.get("/", response_class=HTMLResponse)
def home() -> str:
    body = (
        "<h1>Busca tus representantes</h1>"
        "<p>Ingresa el nombre de tu comuna para conocer a todos tus representantes electos "
        "actualmente en ejercicio: alcaldes, concejales, consejeros regionales, gobernador, "
        "diputados y senadores.</p>"
        f"{search_input()}"
        "<div id='suggestions' class='suggestions'></div>"
    )
    return HTMLResponse(page("Mis Representantes", body, search_autocomplete_script()))


@router.get("/comuna/buscar", response_class=HTMLResponse)
def search_commune_page(q: str, session: Session = Depends(get_session)) -> str:
    normalized_q = _normalize(q)
    rows = session.scalars(select(Commune).order_by(Commune.name)).all()
    communes = [c for c in rows if normalized_q in _normalize(c.name)][:10]

    if not communes:
        body = (
            "<h1>No se encontraron comunas</h1>"
            f"<p>No hay resultados para <strong>{escape(q)}</strong>.</p>"
            f"{search_input()}"
        )
        return HTMLResponse(
            page("Comuna no encontrada - Mis Representantes", body, search_autocomplete_script())
        )

    if len(communes) == 1:
        return RedirectResponse(url=f"/comuna/{communes[0].slug}", status_code=302)

    suggestions_html = " ".join(suggestion_link(c.name, c.slug) for c in communes)
    body = (
        f"<h1>Resultados para {escape(q)}</h1>"
        f"<p>Selecciona una comuna:</p>"
        f"<div class='suggestions'>{suggestions_html}</div>"
        f"{search_input()}"
    )
    return HTMLResponse(page("Resultados - Mis Representantes", body, search_autocomplete_script()))


@router.get("/comuna/{slug}", response_class=HTMLResponse)
def commune_detail(slug: str, session: Session = Depends(get_session)) -> str:
    commune = session.scalar(select(Commune).where(Commune.slug == slug))
    if commune is None:
        raise HTTPException(status_code=404, detail="Comuna no encontrada")

    stmt = (
        select(Representative)
        .where(Representative.commune_id == commune.id)
        .options(
            selectinload(Representative.office),
            selectinload(Representative.party),
            selectinload(Representative.terms),
            selectinload(Representative.social_accounts),
            selectinload(Representative.commune)
            .selectinload(Commune.province)
            .selectinload(Province.region),
        )
        .order_by(Representative.office_id, Representative.full_name)
    )
    reps = session.scalars(stmt).all()

    if not reps:
        body = (
            f"<h1>{escape(commune.name)}</h1>"
            "<p class='empty'>No hay representantes registrados para esta comuna.</p>"
            f"{search_input()}"
        )
        return HTMLResponse(
            page(f"{commune.name} - Mis Representantes", body, search_autocomplete_script())
        )

    groups: list[tuple[str, str, set[str]]] = [
        ("Comuna: alcalde y concejales", "comuna", {"ALCALDE", "CONCEJAL"}),
        ("Región: gobernador y consejeros regionales", "region", {"GOBERNADOR", "CORE"}),
        ("Diputados y diputadas", "diputados", {"DIPUTADO"}),
        ("Senadoras y senadores", "senadores", {"SENADOR"}),
    ]

    group_cards: dict[str, list[str]] = {title: [] for title, _, _ in groups}
    for rep in reps:
        term = rep.terms[0] if rep.terms else None
        term_text = (
            f"{term.start_date.strftime('%d/%m/%Y')} – {term.end_date.strftime('%d/%m/%Y')}"
            if term
            else "No informado"
        )
        region_name = (
            rep.commune.province.region.name
            if rep.commune and rep.commune.province and rep.commune.province.region
            else ""
        )
        social_links = [
            f"<a href='{escape(s.url)}' target='_blank' rel='noopener'>{escape(_social_label(s.platform))}</a>"
            for s in rep.social_accounts
        ]
        card = representative_card(
            full_name=rep.full_name,
            office_name=rep.office.name,
            jurisdiction=rep.jurisdiction,
            commune_name=rep.commune.name,
            region_name=region_name,
            party_name=rep.party.name if rep.party else None,
            email=rep.email,
            term_text=term_text,
            photo_url=rep.photo_url,
            social_links=social_links,
        )
        for title, _group_id, codes in groups:
            if rep.office.code in codes:
                group_cards[title].append(card)
                break

    group_sections = []
    for title, group_id, _ in groups:
        cards = group_cards[title]
        if cards:
            group_sections.append(group_section(title, "".join(cards), group_id))
        else:
            group_sections.append(
                group_section(
                    title,
                    "<p class='empty'>Sin representantes en este grupo.</p>",
                    group_id,
                )
            )

    body = (
        f"<h1>Representantes de {escape(commune.name)}</h1>"
        f"{search_input()}" + "<div class='results'>" + "".join(group_sections) + "</div>"
    )
    scripts = f"{search_autocomplete_script()} {accordion_script()}"
    return HTMLResponse(page(f"{commune.name} - Mis Representantes", body, scripts))
