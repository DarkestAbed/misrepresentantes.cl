"""Scraper for current parliamentarians (senadores + diputados) from BCN.

Source: Biblioteca del Congreso Nacional
  https://www.bcn.cl/historiapolitica/resenas_parlamentarias/

The BCN site (no Cloudflare, no JS challenge, simple httpx-friendly) exposes
two indexed listings of currently-in-office parliamentarians:

  - Diputados:  ?categ=en_ejercicio&filtros=1  (155 entries, 4 pages)
  - Senadores:  ?categ=en_ejercicio&filtros=2  (50 entries, 2 pages)

Each per-politician wiki page (e.g. /wiki/Jorge_Alessandri_Vergara) has:

  - Full name (in <h1>)
  - Photo URL: /historiapolitica/getimagenbiografia/{first2}/{next2}/{Slug}.jpg
  - "Trayectoria Parlamentaria" table with rows of:
      Cargo (Diputado/Senador) | Period (YYYY-YYYY) | Nth District / Circ. | Party
  - "Redes Sociales" block: Facebook, Instagram, X/Twitter personal URLs
  - "Ficha de C.Diputados" link → camara.cl ficha with prmId=N (diputados only)

BCN does NOT publish email addresses — for those we cross-reference:
  - Senators: Senado.cl per-senator page (parsed by senado.py)
  - Diputados: Camara.cl per-diputado page (Cloudflare-gated; not always
    available; if blocked, email is left null in the CSV)

The current term for everyone is 2026-2030 (installed 2026-03-11 after the
2025 election). Term dates are parsed from the Trayectoria table.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

import httpx

from .lookups import find_party_abbrev
from .models import OFFICE_DIPUTADO, OFFICE_SENADOR, OfficialRow
from .names import canonicalize

log = logging.getLogger(__name__)

BCN_BASE = "https://www.bcn.cl"
LISTING_URL = (
    BCN_BASE
    + "/historiapolitica/resenas_parlamentarias/index.html?categ=en_ejercicio&filtros={filtros}&pagina={page}&K=1"
)
WIKI_URL = BCN_BASE + "/historiapolitica/resenas_parlamentarias/wiki/{slug}"
PHOTO_URL = BCN_BASE + "/historiapolitica/getimagenbiografia/{p1}/{p2}/{slug}.jpg"

CACHE = Path(__file__).resolve().parents[2] / "scrape_data" / ".cache" / "bcn"
CACHE.mkdir(parents=True, exist_ok=True)

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Current term (post-2025 election, installed 2026-03-11)
DIPUTADO_TERM_START = date(2026, 3, 11)
DIPUTADO_TERM_END = date(2030, 3, 10)
SENADOR_TERM_START = date(2026, 3, 11)
SENADOR_TERM_END = date(2034, 3, 10)


# ---------------------------------------------------------------------------
# Step 1: fetch the listing pages and collect wiki slugs
# ---------------------------------------------------------------------------

# We fetch the first page to detect pagination, then fetch all subsequent pages.
WIKI_LINK_RE = re.compile(r'href="(/historiapolitica/resenas_parlamentarias/wiki/[^"]+)"', re.IGNORECASE)
PAGINATION_RE = re.compile(r"pagina=(\d+)")


def _fetch_listing(filtros: int, max_pages: int = 6) -> list[str]:
    """Return list of wiki slugs (last URL segment, e.g. "Jorge_Alessandri_Vergara")."""
    cache_key = f"listing_f{filtros}"
    out: list[str] = []
    for page in range(1, max_pages + 1):
        cache_path = CACHE / f"{cache_key}_p{page}.html"
        if not cache_path.exists():
            url = LISTING_URL.format(filtros=filtros, page=page)
            try:
                r = httpx.get(url, headers={"User-Agent": UA}, timeout=20, follow_redirects=True)
                r.raise_for_status()
            except Exception as e:
                log.warning(f"BCN listing {filtros} p{page} failed: {e}")
                break
            if len(r.text) < 5000:
                log.warning(f"BCN listing {filtros} p{page}: short page, stopping")
                break
            cache_path.write_text(r.text, encoding="utf-8")
            import time
            time.sleep(0.5)
        html = cache_path.read_text(encoding="utf-8")
        for m in WIKI_LINK_RE.finditer(html):
            slug = m.group(1).rsplit("/", 1)[-1]
            if slug not in out:
                out.append(slug)
        if page == 1:
            # Detect last page from pagination links
            pages = sorted({int(p.group(1)) for p in PAGINATION_RE.finditer(html)})
            if pages:
                max_pages = max(max_pages, max(pages))
    return out


# ---------------------------------------------------------------------------
# Step 2: fetch each wiki page and parse
# ---------------------------------------------------------------------------

_NAME_RE = re.compile(r"<h[12][^>]*>([^<]+)</h[12]>")
_PHOTO_RE = re.compile(r'src="(/historiapolitica/getimagenbiografia/[^"]+)"', re.IGNORECASE)
_TRAYECTORIA_RE = re.compile(
    r"Trayectoria Parlamentaria(.*?)(?:Antecedentes Personales|Cargos públicos|Formación|$)",
    re.DOTALL | re.IGNORECASE,
)
_ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
_CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.DOTALL)
_SOCIAL_LINK_RE = re.compile(
    r'href="(https?://(?:www\.)?(?:twitter|x|facebook|instagram|tiktok)\.com/[^"]+)"',
    re.IGNORECASE,
)
_CAMARA_LINK_RE = re.compile(
    r'href="[^"]*prmid=(\d+)[^"]*"',
    re.IGNORECASE,
)


def _clean_text(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    s = unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _parse_period(s: str) -> tuple[int, int] | None:
    """Parse 'YYYY-YYYY' or 'YYYY- a la fecha' or 'YYYY-actualidad'."""
    s = s.strip()
    m = re.search(r"(\d{4})\s*[-–—‐‑‒]\s*(\d{4})", s)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(\d{4})\s*[-–—‐‑‒]\s*(?:a\s+la\s+fecha|actualidad|presente)", s, re.IGNORECASE)
    if m:
        return int(m.group(1)), None
    m = re.search(r"(\d{4})", s)
    if m:
        return int(m.group(1)), None
    return None


def _parse_trayectoria(html: str) -> list[dict]:
    """Parse the Trayectoria Parlamentaria table; return list of term dicts."""
    m = _TRAYECTORIA_RE.search(html)
    if not m:
        return []
    block = m.group(1)
    rows: list[dict] = []
    for row_m in _ROW_RE.finditer(block):
        cells_raw = _CELL_RE.findall(row_m.group(1))
        cells = [_clean_text(c) for c in cells_raw]
        if not cells or all(not c for c in cells):
            continue
        # Look for cargo + period + district + party
        full = " | ".join(cells)
        cargo = None
        for word in ("Diputado", "Diputada", "Senador", "Senadora"):
            if word in full:
                cargo = word
                break
        if not cargo:
            continue
        # Normalize to canonical office strings
        cargo_normalized = "Diputado" if cargo.startswith("Diputad") else "Senador"
        period = None
        for c in cells:
            p = _parse_period(c)
            if p:
                period = p
                break
        if not period:
            continue
        # District / circunscripcion
        district = None
        circunscripcion = None
        for c in cells:
            # Match "10º Distrito" / "3er Distrito" / "3 er Distrito" / "10° Distrito"
            md = re.search(
                r"(\d+)\s*(?:er|[º°o]\.?)?\s*Distrito",
                c,
                re.IGNORECASE,
            )
            if md:
                district = int(md.group(1))
            # "Circunscripción N° 3", "15ª Circunscripción", "Circunscripción 3"
            mc = re.search(
                r"(?:(\d+)\s*[ªº°o]\s*)?Circunscripci[oó]n\s*(?:N[°ºo]\s*)?(\d+)?",
                c,
                re.IGNORECASE,
            )
            if mc:
                # Group 1 is the ordinal-style number, group 2 is the N°-style
                for g in (mc.group(1), mc.group(2)):
                    if g:
                        circunscripcion = int(g)
                        break
            mreg = re.search(r"Regi[oó]n\s+(\d+)", c, re.IGNORECASE)
            if mreg and not district and not circunscripcion:
                circunscripcion = int(mreg.group(1))
        # Party: try multiple patterns. BCN formats are inconsistent.
        party = None
        # 1. "Partido XYZ"
        for c in cells:
            mp = re.search(r"Partido\s+(.+)", c)
            if mp:
                party = mp.group(1).strip()
                break
        if not party:
            # 2. The full cell text is "Senador 2026 - 2030 Nª Circunscripción Party"
            # Strip the known fields and the remainder is the party.
            for c in cells:
                cleaned = c
                # Remove cargo (handles both masculine and feminine)
                cleaned = re.sub(r"^(Senador|Senadora|Diputado|Diputada)\s*", "", cleaned)
                # Remove period
                cleaned = re.sub(r"\d{4}\s*[-–—‐‑‒]\s*\d{4}\s*", "", cleaned)
                # Remove district
                cleaned = re.sub(r"\d+\s*(?:er|[ªº°o]\.?)?\s*Distrito\s*", "", cleaned, flags=re.IGNORECASE)
                # Remove circunscripcion
                cleaned = re.sub(r"(?:\d+\s*[ªº°o]\s*)?Circunscripci[oó]n\s*(?:N[°ºo]\s*)?\d*\s*", "", cleaned, flags=re.IGNORECASE)
                # Strip the leading "a" or "o" if it remains from "Senador"+"a"
                cleaned = re.sub(r"^[ao]\s+", "", cleaned)
                # Strip any leading district ordinal that got glued to the party
                # e.g. "11a Independiente" -> "Independiente"
                cleaned = re.sub(r"^\d+\s*[a-zªº°o]?\s+", "", cleaned)
                cleaned = cleaned.strip()
                if cleaned and len(cleaned) < 80:
                    party = cleaned
                    break
        rows.append({
            "cargo": cargo_normalized,
            "period": period,
            "district": district,
            "circunscripcion": circunscripcion,
            "party": party,
        })
    return rows


def _parse_socials(html: str) -> dict[str, str]:
    """Extract personal social URLs, filtering out BCN's own."""
    out: dict[str, str] = {}
    bcn_socials = {
        "facebook.com/bcn.cl",
        "twitter.com/bcncl",
        "instagram.com/bcn_cl",
    }
    for m in _SOCIAL_LINK_RE.finditer(html):
        url = m.group(1)
        if any(s in url for s in bcn_socials):
            continue
        if "twitter.com" in url or "x.com" in url:
            out.setdefault("twitter", url)
        elif "facebook.com" in url:
            out.setdefault("facebook", url)
        elif "instagram.com" in url:
            out.setdefault("instagram", url)
        elif "tiktok.com" in url:
            out.setdefault("tiktok", url)
    return out


def _fetch_wiki(slug: str) -> dict | None:
    cache_path = CACHE / f"wiki_{slug}.html"
    if not cache_path.exists():
        url = WIKI_URL.format(slug=slug)
        try:
            r = httpx.get(url, headers={"User-Agent": UA}, timeout=20, follow_redirects=True)
            r.raise_for_status()
        except Exception as e:
            log.warning(f"BCN wiki {slug} failed: {e}")
            return None
        cache_path.write_text(r.text, encoding="utf-8")
        import time
        time.sleep(0.3)
    html = cache_path.read_text(encoding="utf-8")

    # Name
    name_m = _NAME_RE.search(html)
    if not name_m:
        return None
    name = _clean_text(name_m.group(1))

    # Photo
    photo_url = None
    pm = _PHOTO_RE.search(html)
    if pm:
        photo_url = urljoin(BCN_BASE, pm.group(1))

    # Trayectoria
    trayectoria = _parse_trayectoria(html)

    # Socials
    socials = _parse_socials(html)

    # Camara prmId
    prm_id = None
    cm = _CAMARA_LINK_RE.search(html)
    if cm:
        prm_id = int(cm.group(1))

    return {
        "name": name,
        "slug": slug,
        "photo_url": photo_url,
        "trayectoria": trayectoria,
        "socials": socials,
        "prm_id": prm_id,
    }


# ---------------------------------------------------------------------------
# Build OfficialRow list
# ---------------------------------------------------------------------------

_REGION_PREFIX_RE = re.compile(r"^Regi(?:ó|o)n\s+", re.IGNORECASE)


def _region_canonical(raw: str) -> str:
    raw = raw.strip()
    no_prefix = _REGION_PREFIX_RE.sub("", raw)
    no_prefix = re.sub(r"^(?:de(?:l?)\s+|Metropolitana\s+de\s+)", "", no_prefix, flags=re.IGNORECASE)
    return no_prefix.strip().title()


def _build_row(d: dict, office: str) -> OfficialRow | None:
    """Build an OfficialRow for the current term from BCN data."""
    name = canonicalize(d["name"])
    warnings: list[str] = []

    # Find the current (most recent) term for this office.
    # Multiple terms may exist; we want the one with the latest start year.
    # Cargo is canonical: "Diputado" or "Senador" (we normalize from Diputada/Senadora).
    office_cargo = "Diputado" if office == OFFICE_DIPUTADO else "Senador"
    trayectoria = d.get("trayectoria", [])
    matching = [t for t in trayectoria if t["cargo"] == office_cargo]
    if not matching:
        return None
    # Most recent = max start year
    current = max(
        matching,
        key=lambda t: t["period"][0] if t["period"] and t["period"][0] else 0,
    )

    period_start, period_end = current["period"]
    party = current.get("party")
    party_abbrev = find_party_abbrev(party) if party else None
    if party and not party_abbrev:
        # Independientes are not an "unknown party" — they're legitimately
        # unaffiliated. Only warn for truly unknown parties.
        upper = party.strip().upper()
        if not (
            upper == "IND"
            or upper.startswith("IND ")
            or upper.startswith("INDEPENDIENTE")
            or "CANDIDATURA INDEPENDIENTE" in upper
        ):
            warnings.append(f"unknown party {party!r}")

    district = current.get("district")
    circunscripcion = current.get("circunscripcion")
    region_canonical = None

    # Build jurisdiction
    if office == OFFICE_DIPUTADO:
        jurisdiction = f"Distrito {district}" if district else "Distrito ?"
    else:  # SENADOR
        jurisdiction = (
            f"Circunscripción {circunscripcion}" if circunscripcion else "Circunscripción ?"
        )

    # BCN does not publish region; infer from district via seed if available.
    # We leave region_name as None for now (BCN source).

    # Term dates
    if period_start and period_end:
        # Convert YYYY to YYYY-03-11 / YYYY-03-10 per SERVEL convention
        # The "end" year for the current term is the actual end year
        term_start = date(period_start, 3, 11)
        term_end = date(period_end, 3, 10)
    else:
        # Fallback: assume current 2026-2030 cohort
        if office == OFFICE_SENADOR:
            term_start, term_end = SENADOR_TERM_START, SENADOR_TERM_END
        else:
            term_start, term_end = DIPUTADO_TERM_START, DIPUTADO_TERM_END
        warnings.append("no period in Trayectoria, using 2026-2030 default")

    social_parts: list[str] = []
    for k in ("twitter", "facebook", "instagram", "youtube", "tiktok"):
        v = d.get("socials", {}).get(k)
        if v:
            social_parts.append(f"{k}={v}")
    socials = ";".join(social_parts)

    notes_parts: list[str] = []
    if d.get("prm_id"):
        notes_parts.append(f"camara_prmId={d['prm_id']}")
    full_periods = ",".join(
        f"{t['cargo']} {t['period'][0]}-{t['period'][1] or '?'}" for t in trayectoria
    )
    if full_periods:
        notes_parts.append(f"trayectoria={full_periods}")

    if not d.get("photo_url"):
        warnings.append("no photo")
    if not socials:
        warnings.append("no socials")
    if not party:
        warnings.append("no party")

    return OfficialRow(
        full_name=name,
        office_code=office,
        district=district,
        circunscripcion=circunscripcion,
        region_name=region_canonical,
        jurisdiction=jurisdiction,
        photo_url=d.get("photo_url"),
        party_abbreviation=party_abbrev,
        term_start_date=term_start,
        term_end_date=term_end,
        source_url=WIKI_URL.format(slug=d["slug"]),
        socials=socials,
        source_id=f"bcn:{d['slug']}",
        notes=";".join(notes_parts),
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def scrape_diputados() -> list[OfficialRow]:
    log.info("fetching BCN diputado listing")
    slugs = _fetch_listing(filtros=1)
    log.info(f"  {len(slugs)} diputado slugs")
    # Drop slugs that are in the senator list — those get covered by scrape_senadores
    sen_slugs = set(_fetch_listing(filtros=2))
    log.info(f"  {len(sen_slugs)} senador slugs (overlap will be dedup'd)")
    filtered = [s for s in slugs if s not in sen_slugs]
    log.info(f"  {len(filtered)} diputado-only slugs after dedup")
    return _scrape_slugs(filtered, OFFICE_DIPUTADO)


def scrape_senadores() -> list[OfficialRow]:
    log.info("fetching BCN senador listing")
    slugs = _fetch_listing(filtros=2)
    log.info(f"  {len(slugs)} senador slugs")
    return _scrape_slugs(slugs, OFFICE_SENADOR)


def _scrape_slugs(slugs: list[str], office: str) -> list[OfficialRow]:
    rows: list[OfficialRow] = []
    for i, slug in enumerate(slugs):
        data = _fetch_wiki(slug)
        if not data:
            continue
        row = _build_row(data, office)
        if row:
            rows.append(row)
        if (i + 1) % 25 == 0:
            log.info(f"  scraped {i+1}/{len(slugs)}")
    return rows


def scrape_all() -> list[OfficialRow]:
    rows: list[OfficialRow] = []
    rows.extend(scrape_senadores())
    rows.extend(scrape_diputados())
    log.info(f"Total: {len(rows)} OfficialRow from BCN")
    return rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = scrape_all()
    print(f"\n=== {len(rows)} total rows ===")
    from collections import Counter
    by_office = Counter(r.office_code for r in rows)
    for k, v in sorted(by_office.items()):
        print(f"  {k}: {v}")
    print("\n=== 5 sample rows ===")
    for r in rows[:5]:
        print(
            f"  {r.office_code:10s} {r.full_name:45s} "
            f"dist={r.district} circ={r.circunscripcion} "
            f"party={r.party_abbreviation} "
            f"term={r.term_start_date}..{r.term_end_date}"
        )
    print("\n=== 5 diputado samples ===")
    for r in [r for r in rows if r.office_code == OFFICE_DIPUTADO][:5]:
        print(
            f"  {r.full_name:45s} dist={r.district} "
            f"party={r.party_abbreviation} photo={'Y' if r.photo_url else 'N'} "
            f"socials={'Y' if r.socials else 'N'}"
        )
    no_party = sum(1 for r in rows if not r.party_abbreviation)
    no_photo = sum(1 for r in rows if not r.photo_url)
    no_socials = sum(1 for r in rows if not r.socials)
    print(f"\n{no_party} sin partido, {no_photo} sin foto, {no_socials} sin socials")
