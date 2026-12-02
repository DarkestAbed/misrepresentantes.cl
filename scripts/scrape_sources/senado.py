"""Scraper for current senators (2025-elected, in office as of 2026-07-20).

Sources:
1. Senado.cl listing page (server-rendered HTML):
   https://www.senado.cl/senadoras-y-senadores/listado-de-senadoras-y-senadores
   → name, circunscripción, región, party for all 50 senators
   → per-senator slug URL like /senadoras-y-senadores/pedro-araya-guerrero-sen
2. Senado.cl per-senator page (Next.js / _next/image CDN):
   https://www.senado.cl/senadoras-y-senadores/listado-de-senadoras-y-senadores/{slug}-sen
   → email, phone, Facebook, Twitter, Instagram, photo (via cdn.senado.cl), term years

NOTE: deliberately NO enrichment from live.decidechile.cl — its API returns
senator RUTs (national IDs), which must never enter OfficialRow or the DB.

The current senate has 50 seats. The 2025 election elected 25 senators to seats
whose previous holder's term ended 2025-03-11; the remaining 25 are 2021-elected
senators whose term runs to 2029-03-10 (or 2031-03-10 for the older cohort).
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date
from html import unescape
from pathlib import Path

from playwright.async_api import async_playwright

from .models import OFFICE_SENADOR, OfficialRow
from .names import canonicalize, slugify
from .names import strip_accents as _strip_accents

log = logging.getLogger(__name__)

LISTING_URL = "https://www.senado.cl/senadoras-y-senadores/listado-de-senadoras-y-senadores"
PER_SENATOR_URL = "https://www.senado.cl/senadoras-y-senadores/listado-de-senadoras-y-senadores/{slug}-sen"

CACHE = Path(__file__).resolve().parents[2] / "scrape_data" / ".cache" / "senado"
CACHE.mkdir(parents=True, exist_ok=True)

# All senate seats have a 4-year term from the election. The 2025 election
# installed the new cohort on 2025-03-11; the 2021 cohort's term ends 2029-03-10.
TERM_START = date(2025, 3, 11)
TERM_END = date(2029, 3, 10)


def _norm(s: str) -> str:
    s = _strip_accents(s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _region_canonical(servvel_region: str) -> str:
    """Strip the 'Región' / 'Regiones' / 'de' / 'del' / 'Metropolitana de' prefix
    and title-case, matching the seed/data.py names."""
    raw = servvel_region.strip()
    no_prefix = re.sub(r"^Regi(?:ón|ones)\s+", "", raw, flags=re.IGNORECASE)
    no_prefix = re.sub(r"^(?:de(?:l?)\s+|Metropolitana\s+de\s+)", "", no_prefix, flags=re.IGNORECASE)
    return no_prefix.strip().title()


# ---------------------------------------------------------------------------
# Party mapping
# ---------------------------------------------------------------------------

_PARTY_MAP: dict[str, str | None] = {
    "P.P.D.": "PPD",
    "P.S.": "PS",
    "R.N.": "RN",
    "P.C.": "PC",
    "P.C": "PC",
    "P.D.C.": "DC",
    "U.D.I.": "UDI",
    "EVOPOLI": "EVO",
    "EVÓPOLI": "EVO",
    "PR.D": "PRCh",
    "REPUBLICANO": "PRCh",
    "PARTIDO REPUBLICANO": "PRCh",
    "FRENTE AMPLIO": "FA",
    "LIBERAL": "PL",
    "DEMÓCRATAS": "PDC",
    "DEMOCRATAS": "PDC",
    "NACIONAL LIBERTARIO": "PNL",
    "F.R.E.V.S.": "FRVS",
    "INDEPENDIENTE": None,
    "INDEPENDIENTES": None,
    "IND": None,
}


def _party_abbrev(senado_party: str | None) -> str | None:
    if not senado_party:
        return None
    s = senado_party.strip()
    if s in _PARTY_MAP:
        return _PARTY_MAP[s]
    for k, v in _PARTY_MAP.items():
        if _norm(k) == _norm(s):
            return v
    return None


# ---------------------------------------------------------------------------
# Step 1: fetch the listing page
# ---------------------------------------------------------------------------

SENATOR_BLOCK_RE = re.compile(
    r"^\s*(?P<name>[A-ZÁÉÍÓÚÑ][^\n]+?)\s*$"
    r"\s*\n\s*Circunscripción\s*$"
    r"\s*\n\s*(?P<circ>\d+)\s*$"
    r"\s*\n\s*Regi(?:ón|ones)\s+(?P<region>[^\n]+?)\s*$"
    r"\s*\n\s*Partido\s*$"
    r"\s*\n\s*(?P<partido>[^\n]+?)\s*$",
    re.MULTILINE,
)


async def fetch_listing() -> list[dict]:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            locale="es-CL",
            viewport={"width": 1600, "height": 1000},
        )
        page = await ctx.new_page()
        await page.goto(LISTING_URL, wait_until="networkidle", timeout=60_000)
        await page.wait_for_timeout(2000)
        html = await page.content()
        (CACHE / "listing.html").write_text(html, encoding="utf-8")
        await browser.close()

    text = re.sub(r"<[^>]+>", "\n", html)
    text = unescape(text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    slug_to_path: dict[str, str] = {}
    for m in re.finditer(
        r'href="(/senadoras-y-senadores/listado-de-senadoras-y-senadores/[^"]+-sen)"',
        html,
    ):
        path = m.group(1)
        slug = path.rsplit("/", 1)[1]
        if slug.endswith("-sen"):
            slug = slug[:-4]
        slug_to_path[slug] = path

    matches = list(SENATOR_BLOCK_RE.finditer(text))
    log.info(f"  {len(matches)} block matches; {len(slug_to_path)} slug links")

    senators: list[dict] = []
    for m in matches:
        name = m.group("name").strip()
        if not name or any(s in name for s in ("Senado", "Mesa", "Presidente", "Vicepresidente")):
            continue
        name_slug = slugify(name)
        slug_path = slug_to_path.get(name_slug)
        senators.append({
            "name": name,
            "circunscripcion": int(m.group("circ")),
            "region": m.group("region").strip(),
            "party": m.group("partido").strip(),
            "slug_path": slug_path,
            "name_slug": name_slug,
        })
    return senators


# ---------------------------------------------------------------------------
# Step 2: fetch each senator's profile page
# ---------------------------------------------------------------------------

# The Senado page is a Next.js SPA. It has a fully-rendered HTML for the
# senator data on initial load (the social links + email + photo are in
# the static HTML). We don't need to wait for JS.
def _parse_profile(html: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    # Email: any pattern like name@senado.cl
    emails = re.findall(r"([\w.+\-]+@senado\.cl)", html)
    out["email"] = emails[0] if emails else None
    # Phone: look for (56-N) NNN NNNN pattern, filter to actual phones (8+ digits)
    phones = []
    for m in re.finditer(r"\(\s*56\s*-\s*(\d+)\s*\)\s*([\d\s]{6,})", html):
        n = "".join(m.group(2).split())
        if 7 <= len(n) <= 10:
            phones.append(f"(56-{m.group(1)}) {m.group(2).strip()}")
    out["phone"] = phones[0] if phones else None

    # Social: filter out Senado.cl's own socials (the @SenadodeChile etc)
    senate_socials = {
        "facebook.com/SenadodeChile",
        "instagram.com/senadochile",
        "twitter.com/senado_chile",
        "x.com/senado_chile",
    }
    social = {"twitter": None, "facebook": None, "instagram": None, "youtube": None}
    for m in re.finditer(r'href="(https?://(?:www\.)?(?:twitter|x|facebook|instagram|youtube)\.com/[^"]+)"', html):
        url = m.group(1)
        if any(s in url for s in senate_socials):
            continue
        if "twitter.com" in url or "x.com" in url:
            social["twitter"] = url
        elif "facebook.com" in url:
            social["facebook"] = url
        elif "instagram.com" in url:
            social["instagram"] = url
        elif "youtube.com" in url:
            social["youtube"] = url
    out.update(social)

    # Photo: find cdn.senado.cl URL with _600x600.jpg
    photo = None
    for m in re.finditer(r"https?://cdn\.senado\.cl/[^\"'\s]+(?:jpg|jpeg|png|webp)", html, re.IGNORECASE):
        photo = m.group(0)
        if "_600x600" in photo:
            break
    if not photo:
        # Try _next/image wrapping
        m = re.search(r'_next/image\?url=([^&"\']+\.jpg)', html)
        if m:
            from urllib.parse import unquote
            photo = unquote(m.group(1))
    out["photo"] = photo

    # Term years: pick the LATEST "período YYYY-YYYY" on the page (current term).
    # The page lists every term the senator has held, oldest first; we want the
    # most recent. We also handle a few variants ("periodo", "Periodo",
    # "Período Parlamentario", etc.).
    matches = list(re.finditer(r"per[ií]odo\s+(?:parlamentario\s+)?(\d{4})\s*[-–]\s*(\d{4})", html, re.IGNORECASE))
    if matches:
        # Pick the match with the largest start year.
        latest = max(matches, key=lambda m: int(m.group(1)))
        out["term_start_year"] = latest.group(1)
        out["term_end_year"] = latest.group(2)
    else:
        out["term_start_year"] = None
        out["term_end_year"] = None
    return out


async def fetch_profiles(senators: list[dict]) -> dict[str, dict]:
    """For each senator with a slug_path, fetch the per-senator profile page
    and parse email/phone/socials/photo. Returns a mapping senator name -> data.
    """
    profiles: dict[str, dict] = {}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            locale="es-CL",
            viewport={"width": 1600, "height": 1000},
        )
        page = await ctx.new_page()
        for i, s in enumerate(senators):
            if not s.get("slug_path"):
                log.warning(f"no slug for {s['name']}")
                continue
            url = f"https://www.senado.cl{s['slug_path']}"
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                await page.wait_for_timeout(800)
                html = await page.content()
                data = _parse_profile(html)
                profiles[s["name"]] = data
                if (i + 1) % 10 == 0:
                    log.info(f"  fetched {i+1}/{len(senators)} profiles")
            except Exception as e:
                log.warning(f"profile fetch failed for {s['name']}: {e}")
        await browser.close()
    return profiles


# ---------------------------------------------------------------------------
# Build OfficialRow list
# ---------------------------------------------------------------------------

def _term_dates(start_year: str | None, end_year: str | None) -> tuple[date, date]:
    """Return (start, end) ISO dates for a senator's term, defaulting to
    2025-03-11..2029-03-10 if years are not provided.
    """
    try:
        if start_year and end_year:
            sy, ey = int(start_year), int(end_year)
            # For cohorts whose term ends mid-year, the convention used by
            # SERVEL is start=03-11 and end=03-10.
            return date(sy, 3, 11), date(ey, 3, 10)
    except (ValueError, TypeError):
        pass
    return TERM_START, TERM_END


def _build_row(s: dict, profile: dict | None) -> OfficialRow:
    name = s["name"]
    region = _region_canonical(s["region"])
    party_abbrev = _party_abbrev(s["party"])
    jurisdiction = f"Circunscripción {s['circunscripcion']} - {region}"
    email: str | None = None
    phone: str | None = None
    photo_url: str | None = None
    socials_parts: list[str] = []
    warnings: list[str] = []
    term_start, term_end = TERM_START, TERM_END
    if profile:
        email = profile.get("email")
        phone = profile.get("phone")
        photo_url = profile.get("photo")
        for k in ("twitter", "facebook", "instagram", "youtube"):
            v = profile.get(k)
            if v:
                socials_parts.append(f"{k}={v}")
        ts_year = profile.get("term_start_year")
        te_year = profile.get("term_end_year")
        if ts_year and te_year:
            term_start, term_end = _term_dates(ts_year, te_year)
    if not photo_url:
        warnings.append("no photo")
    if not email:
        warnings.append("no email")
    socials = ";".join(socials_parts)
    return OfficialRow(
        full_name=canonicalize(name),
        office_code=OFFICE_SENADOR,
        region_name=region,
        circunscripcion=s["circunscripcion"],
        jurisdiction=jurisdiction,
        photo_url=photo_url,
        email=email,
        party_abbreviation=party_abbrev,
        term_start_date=term_start,
        term_end_date=term_end,
        source_url=LISTING_URL,
        socials=socials,
        source_id=f"senado:{slugify(name)}",
        notes=f"phone={phone}" if phone else "",
        warnings=warnings,
    )


def scrape() -> list[OfficialRow]:
    return asyncio.run(_scrape_async())


async def _scrape_async() -> list[OfficialRow]:
    log.info("fetching Senado.cl listing")
    senators = await fetch_listing()
    log.info(f"  {len(senators)} senators parsed")
    if not senators:
        return []
    log.info("fetching per-senator profiles")
    profiles = await fetch_profiles(senators)
    log.info(f"  {len(profiles)} profiles fetched")
    rows = [_build_row(s, profiles.get(s["name"])) for s in senators]
    return rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = scrape()
    print(f"\n=== {len(rows)} senators ===")
    for r in rows[:5]:
        print(f"  {r.full_name:45s} circ={r.circunscripcion} region={r.region_name} party={r.party_abbreviation} email={r.email} term={r.term_start_date}..{r.term_end_date}")
    print("\n=== Last 3 ===")
    for r in rows[-3:]:
        print(f"  {r.full_name:45s} circ={r.circunscripcion} region={r.region_name} party={r.party_abbreviation} email={r.email} term={r.term_start_date}..{r.term_end_date}")
    missing_email = sum(1 for r in rows if not r.email)
    missing_photo = sum(1 for r in rows if not r.photo_url)
    print(f"\n{missing_email} senators without email, {missing_photo} without photo")
