"""Per-representative detail page: tabs for contact, voting, attendance, etc."""
from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.db.session import get_session
from app.models import (
    AttendanceSummary,
    Commune,
    Fact,
    Initiative,
    Representative,
    RollCall,
    Vote,
    WorkSummary,
)
from app.models.base import OfficeCode
from app.pages.components import card, nav_tabs, page, pct, table
from app.security.age_gate import is_age_verified

TAB_LABELS: dict[str, str] = {
    "general": "General",
    "contacto": "Contacto",
    "votaciones": "Votaciones",
    "iniciativas": "Iniciativas",
    "asistencia": "Asistencia",
    "resumen": "Resumen",
    "hechos": "Hechos",
}


def _tab_links(slug: str, office_code: str, rep_id: int, active: str) -> list[tuple[str, str, bool]]:
    out = []
    for key, label in TAB_LABELS.items():
        href = f"/comuna/{slug}/{office_code}/{rep_id}/{key}"
        out.append((label, href, key == active))
    return out


def _general(rep: Representative) -> str:
    parts = [card(f"<h1>{rep.full_name}</h1><p class='muted'>{rep.office.display_name}</p>")]
    summary = rep.bio_summary or "Sin biografía disponible."
    parts.append(card(f"<h3>Biografía</h3><p>{summary}</p>"))
    if rep.party:
        party_color = rep.party.color_hex
        parts.append(
            card(
                f"<h3>Partido</h3>"
                f"<p><span class='tag-party' style='color:{party_color}'>{rep.party.abbreviation}</span> "
                f"{rep.party.name} · {rep.party.ideology_lean}</p>"
            )
        )
    if rep.pact:
        parts.append(card(f"<h3>Pacto</h3><p>{rep.pact.name} ({rep.pact.election_year})</p>"))
    period = f"{rep.period_start}"
    if rep.period_end:
        period += f" – {rep.period_end}"
    else:
        period += " – actual"
    parts.append(card(f"<h3>Período</h3><p>{period} · mandato #{rep.term_number}</p>"))
    return "".join(parts)


def _contact(rep: Representative) -> str:
    blocks: list[str] = []
    if rep.contacts:
        rows: list[list[str]] = []
        for c in rep.contacts:
            value = _render_contact_value(c.kind.value, c.value)
            verified = " ✓" if c.is_verified else ""
            rows.append([c.kind.value, value, ("Sí" if c.is_verified else "No") + verified])
        blocks.append(card(f"<h3>Contacto</h3>{table(['Tipo', 'Valor', 'Verificado'], rows)}"))
    if rep.social_accounts:
        rows = [[s.platform.value, f"<a href='{s.url}' target='_blank' rel='noopener'>@{s.handle}</a>"] for s in rep.social_accounts]
        blocks.append(card(f"<h3>Redes sociales</h3>{table(['Plataforma', 'Cuenta'], rows)}"))
    if not blocks:
        blocks.append(card("<p class='muted'>Sin información de contacto publicada.</p>"))
    return "".join(blocks)


def _render_contact_value(kind: str, value: str) -> str:
    if kind.startswith("EMAIL"):
        return f"<a href='mailto:{value}'>{value}</a>"
    if kind == "PHONE":
        return f"<a href='tel:{value.replace(' ', '')}'>{value}</a>"
    return f"<a href='{value}' target='_blank' rel='noopener'>{value}</a>"


def _votaciones(rep_id: int, session: Session) -> str:
    stmt = (
        select(Vote, RollCall)
        .join(RollCall, RollCall.id == Vote.roll_call_id)
        .where(Vote.representative_id == rep_id)
        .order_by(RollCall.date.desc())
        .limit(50)
    )
    rows = []
    for vote, roll in session.execute(stmt).all():
        rows.append(
            [
                str(roll.date),
                roll.chamber.value,
                roll.title,
                vote.position.value,
            ]
        )
    if not rows:
        return card("<p class='muted'>Sin votaciones registradas.</p>")
    return card(
        "<h3>Últimas votaciones</h3>"
        + table(["Fecha", "Cámara", "Materia", "Voto"], rows)
    )


def _iniciativas(rep_id: int, session: Session) -> str:
    stmt = (
        select(Initiative)
        .where(Initiative.representative_id == rep_id)
        .order_by(Initiative.filed_at.desc())
    )
    items = session.scalars(stmt).all()
    if not items:
        return card("<p class='muted'>Sin iniciativas registradas.</p>")
    blocks = []
    for i in items:
        link = f"<a href='{i.url}' target='_blank' rel='noopener'>Enlace</a>" if i.url else ""
        blocks.append(
            card(
                f"<h3>{i.title}</h3>"
                f"<p class='muted'>{i.kind.value} · {i.filed_at} · {i.status} {link}</p>"
                f"<p>{i.summary}</p>"
            )
        )
    return "".join(blocks)


def _asistencia(rep_id: int, session: Session) -> str:
    stmt = (
        select(AttendanceSummary)
        .where(AttendanceSummary.representative_id == rep_id)
        .order_by(AttendanceSummary.period.desc())
    )
    rows = list(session.scalars(stmt).all())
    if not rows:
        return card("<p class='muted'>Sin resumen de asistencia registrado.</p>")
    blocks = []
    for r in rows:
        blocks.append(
            card(
                f"<h3>Período {r.period}</h3>"
                f"<p>Asistencia: {r.attended} / {r.total_sessions} {pct(r.attended, r.total_sessions)}</p>"
                f"<p>Ausencias justificadas: {r.justified_absence} · injustificadas: {r.unjustified_absence}</p>"
            )
        )
    return "".join(blocks)


def _resumen(rep_id: int, session: Session) -> str:
    stmt = select(WorkSummary).where(WorkSummary.representative_id == rep_id)
    rows = list(session.scalars(stmt).all())
    if not rows:
        return card("<p class='muted'>Sin resumen de trabajo publicado.</p>")
    blocks = []
    for w in rows:
        blocks.append(
            card(
                f"<h3>{w.theme.value} ({w.period})</h3>"
                f"<p>{w.text}</p>"
            )
        )
    return "".join(blocks)


def _hechos(rep_id: int, session: Session) -> str:
    stmt = select(Fact).where(Fact.representative_id == rep_id)
    rows = list(session.scalars(stmt).all())
    if not rows:
        return card("<p class='muted'>Sin hechos publicados.</p>")
    items = []
    for f in rows:
        source = f"<a href='{f.source_url}' target='_blank' rel='noopener'>Fuente</a>" if f.source_url else ""
        verified = "✓ verificado" if f.verified else "sin verificar"
        items.append(f"<li>{f.claim} <span class='muted'>({verified} {source})</span></li>")
    return card("<h3>Hechos relevantes</h3><ul>" + "".join(items) + "</ul>")


_TAB_RENDERERS = {
    "general": lambda rep, rep_id, session: _general(rep),
    "contacto": lambda rep, rep_id, session: _contact(rep),
    "votaciones": lambda rep, rep_id, session: _votaciones(rep_id, session),
    "iniciativas": lambda rep, rep_id, session: _iniciativas(rep_id, session),
    "asistencia": lambda rep, rep_id, session: _asistencia(rep_id, session),
    "resumen": lambda rep, rep_id, session: _resumen(rep_id, session),
    "hechos": lambda rep, rep_id, session: _hechos(rep_id, session),
}


def _render_tab(active_tab: str, rep: Representative, rep_id: int, session: Session) -> str:
    return _TAB_RENDERERS[active_tab](rep, rep_id, session)


def _load_rep(rep_id: int, session: Session) -> Representative:
    stmt = (
        select(Representative)
        .where(Representative.id == rep_id)
        .options(
            selectinload(Representative.office),
            selectinload(Representative.party),
            selectinload(Representative.pact),
            selectinload(Representative.commune),
            selectinload(Representative.contacts),
            selectinload(Representative.social_accounts),
        )
    )
    rep = session.scalar(stmt)
    if rep is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    return rep


def detail_get(
    request: Request,
    slug: str,
    office_code: str,
    rep_id: int,
    tab: str,
    session: Session,
) -> HTMLResponse:
    settings = get_settings()
    if not is_age_verified(request, settings.app_secret):
        raise HTTPException(status_code=403, detail="age gate required")

    try:
        OfficeCode(office_code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Código de cargo inválido") from exc

    rep = _load_rep(rep_id, session)
    if rep.commune.slug != slug or rep.office.code.value != office_code:
        raise HTTPException(status_code=404, detail="Representante no encontrado en esta comuna/cargo")

    active_tab = tab if tab in TAB_LABELS else "general"
    tab_html = nav_tabs(_tab_links(slug, office_code, rep_id, active_tab))
    body = tab_html
    body += _render_tab(active_tab, rep, rep_id, session)

    return HTMLResponse(page(f"{rep.full_name} · misrepresentantes.cl", body))


def register(app: Any) -> None:
    @app.get("/comuna/{slug}/{office_code}/{rep_id}")
    def _detail_no_tab(
        slug: str,
        office_code: str,
        rep_id: int,
        request: Request,
        session: Session = Depends(get_session),
    ) -> HTMLResponse:
        return detail_get(request, slug, office_code, rep_id, "general", session)

    @app.get("/comuna/{slug}/{office_code}/{rep_id}/{tab}")
    def _detail(
        slug: str,
        office_code: str,
        rep_id: int,
        tab: str,
        request: Request,
        session: Session = Depends(get_session),
    ) -> HTMLResponse:
        return detail_get(request, slug, office_code, rep_id, tab, session)
