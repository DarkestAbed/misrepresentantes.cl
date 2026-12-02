"""Scraper for current diputados (in office as of 2026-07-20, 2026-2030 term).

Source: Camara.cl fichas (Cloudflare-protected, requires Playwright Chromium).

The Camara.cl directory at https://www.camara.cl/diputados/diputados.aspx lists
all 156 current diputados in the static HTML, with anchor links to their
`ficha_parlamentaria.aspx?prmId={ID}` page. Each ficha page has:

  - Photo URL: /img.aspx?prmId=GRCL{prmId}
  - Comuna(s): bullet list of communes in the district
  - Distrito Nº N
  - Región: full region name (e.g. "Región Metropolitana de Santiago")
  - Partido: party full name (e.g. "Unión Demócrata Independiente")
  - Período: most recent term (e.g. "2026-2030")
  - Periodos parlamentarios: history list ("2018-2022", "2022-2026", "2026-2030")
  - Email: mailto:name@congreso.cl
  - Sitio web y redes sociales: Facebook, X/Twitter, Instagram (personal)

The current Cámara has 155 seats; we typically see 156 entries because of a
vacancy. Each diputado currently serves 2026-2030 (the new cycle after the
2025 election, installed 2026-03-11).

We emit one OfficialRow per diputado (one row per current term). The 2021-2026
and pre-2021 terms are captured in `notes` (periods) but are not emitted as
separate rows — the user wants current state.

Cloudflare: the directory page and fichas return 403 to a vanilla httpx GET.
Playwright Chromium with a real user-agent bypasses this.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date
from pathlib import Path

from playwright.async_api import async_playwright

from .lookups import find_party_abbrev
from .models import OFFICE_DIPUTADO, OfficialRow
from .names import canonicalize

log = logging.getLogger(__name__)

DIRECTORY_URL = "https://www.camara.cl/diputados/diputados.aspx"
FICHA_URL = "https://www.camara.cl/diputados/detalle/ficha_parlamentaria.aspx?prmId={prmId}"

CACHE = Path(__file__).resolve().parents[2] / "scrape_data" / ".cache" / "camara"
CACHE.mkdir(parents=True, exist_ok=True)

# All current diputados serve 2026-2030 (installed 2026-03-11 after the 2025 election).
TERM_START = date(2026, 3, 11)
TERM_END = date(2030, 3, 10)


# ---------------------------------------------------------------------------
# Step 1: parse the directory page (all 156 current diputados)
# ---------------------------------------------------------------------------

# Match each <a href="...prmID=N">Name</a> anchor; we dedupe by prmID and
# keep the first useful (name-with-surname) version.
_NAME_LINK_RE = re.compile(
    r'<a[^>]*href="[^"]*prmID=(\d+)[^"]*"[^>]*>([^<]+)</a>', re.IGNORECASE
)


def _clean_name(name: str) -> str | None:
    """Strip 'Sr.' / 'Sra.' prefix; reject labels like 'Mesa'."""
    s = name.strip()
    for prefix in ("Sr. ", "Sra. ", "Sr ", "Sra "):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    if not s or len(s) < 4:
        return None
    if not re.match(r"^[A-ZÁÉÍÓÚÑ]", s):
        return None
    # Reject section labels like "Mesa Directiva" (no surname in second position)
    parts = s.split()
    if len(parts) < 2:
        return None
    return s


async def fetch_directory() -> list[dict]:
    """Fetch the Camara directory page and return list of {"prmId": int, "name": str}."""
    cache_path = CACHE / "directory.html"
    if cache_path.exists():
        html = cache_path.read_text(encoding="utf-8")
        log.info(f"  using cached directory ({len(html)} bytes)")
    else:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            ctx = await browser.new_context(
                user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                locale="es-CL",
                viewport={"width": 1600, "height": 1200},
            )
            page = await ctx.new_page()
            await page.goto(DIRECTORY_URL, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(2500)
            html = await page.content()
            await browser.close()
        cache_path.write_text(html, encoding="utf-8")
        log.info(f"  saved directory {len(html)} bytes")

    by_id: dict[int, str] = {}
    for m in _NAME_LINK_RE.finditer(html):
        pid = int(m.group(1))
        name = _clean_name(m.group(2))
        if not name:
            continue
        # Prefer the longer name (with full surname) over the short version
        if pid not in by_id or len(name) > len(by_id[pid]):
            by_id[pid] = name

    out = [{"prmId": pid, "name": n} for pid, n in sorted(by_id.items())]
    log.info(f"  {len(out)} unique diputados in directory")
    return out


# ---------------------------------------------------------------------------
# Step 2: fetch each ficha page and parse
# ---------------------------------------------------------------------------

def _parse_ficha(html: str) -> dict[str, object]:
    """Extract structured data from a single ficha page HTML."""
    out: dict[str, object] = {
        "region": None,
        "district": None,
        "communes": [],
        "party": None,
        "period": None,         # e.g. "2026-2030"
        "periods": [],          # full list e.g. ["2018-2022","2022-2026","2026-2030"]
        "email": None,
        "photo_url": None,
        "socials": {},          # platform -> URL
    }

    # Photo: <img src="/img.aspx?prmId=GRCL{prmId}"> or absolute.
    m = re.search(r'<img[^>]+src="(/img\.aspx\?prmId=GRCL\d+)"', html, re.IGNORECASE)
    if m:
        out["photo_url"] = f"https://www.camara.cl{m.group(1)}"
    else:
        m = re.search(r'<img[^>]+src="(https?://[^"]+camara\.cl[^"]+\.(?:jpg|jpeg|png))"', html, re.IGNORECASE)
        if m:
            out["photo_url"] = m.group(1)

    # Comuna(s), Distrito, Región, Período, Partido: extracted from a single
    # bio block delimited by <br>. The HTML is:
    #   Comuna: ...<br>
    #   Distrito: Nº N<br>
    #   Región: ...<br>
    #   Período: YYYY-YYYY<br>
    #   Partido: ...<br>
    #   Bancada: ...
    bio = re.search(
        r"Comuna(?:s)?\s*:\s*(?P<c>[^<]+?)<br>\s*"
        r"Distrito\s*:\s*N[ºo]\s*(?P<d>\d+)<br>\s*"
        r"Regi(?:ó|o)n\s*:\s*(?P<r>[^<]+?)<br>\s*"
        r"Per(?:í|i)odo\s*:\s*(?P<p>\d{4}-\d{4})<br>\s*"
        r"Partido\s*:\s*(?P<pa>[^<]+?)<br>",
        html,
        re.IGNORECASE,
    )
    if bio:
        out["district"] = int(bio.group("d"))
        out["region"] = bio.group("r").strip()
        out["period"] = bio.group("p").strip()
        out["party"] = bio.group("pa").strip()
        # Comuna(s) is a comma-separated list of communes
        communes_str = bio.group("c").strip()
        communes_str = re.sub(r"<[^>]+>", "", communes_str)  # strip any tags
        out["communes"] = [c.strip().title() for c in communes_str.split(",") if c.strip()]

    # Periodos parlamentarios: a list of <li>YYYY-YYYY</li> inside the
    # "rotulo-ficha-diputados" section that contains "Periodos".
    m = re.search(
        r"rotulo-ficha-diputados[^>]*>\s*Periodos\s+parlamentarios\s*</li>"
        r"(.*?)(?=<div\s+class=\"separa\")",
        html,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        block = m.group(1)
        out["periods"] = re.findall(r"(\d{4}-\d{4})", block)

    # Email: <a href="mailto:N@congreso.cl"> ... N@congreso.cl </a>
    m = re.search(r'<a[^>]+href="mailto:([\w.+\-]+@congreso\.cl)"', html, re.IGNORECASE)
    if m:
        out["email"] = m.group(1).strip()

    # Socials: links inside "Sitio web y redes sociales" block.
    m = re.search(
        r"Sitio web y redes sociales(.*?)(?:Periodos|Trabajo\s+Parlamentario)",
        html,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        block = m.group(1)
        socials: dict[str, str] = {}
        for sm in re.finditer(
            r'<a[^>]+href="(https?://[^"]+)"[^>]*>(?:[^<]*(?:<i[^>]*></i>)?)?\s*'
            r"(Facebook|X|Twitter|Instagram|Youtube|TikTok)\s*</a>",
            block,
            re.IGNORECASE,
        ):
            url = sm.group(1)
            label = sm.group(2).lower()
            # Normalize: camara.cl uses "X" for Twitter
            if label == "x":
                label = "twitter"
            socials[label] = url
        out["socials"] = socials

    return out


async def fetch_fichas(diputados: list[dict]) -> list[dict]:
    """Fetch each diputado's ficha page and return parsed data alongside the directory entry."""
    results: list[dict] = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            locale="es-CL",
            viewport={"width": 1600, "height": 1000},
        )
        page = await ctx.new_page()
        for i, d in enumerate(diputados):
            cache_path = CACHE / f"ficha_{d['prmId']}.html"
            if cache_path.exists():
                html = cache_path.read_text(encoding="utf-8")
            else:
                url = FICHA_URL.format(prmId=d["prmId"])
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    await page.wait_for_timeout(700)
                    html = await page.content()
                    cache_path.write_text(html, encoding="utf-8")
                except Exception as e:
                    log.warning(f"ficha fetch failed for {d['name']} (prmId={d['prmId']}): {e}")
                    continue
            data = _parse_ficha(html)
            data["prmId"] = d["prmId"]
            data["name"] = d["name"]
            results.append(data)
            if (i + 1) % 20 == 0:
                log.info(f"  fetched {i+1}/{len(diputados)} fichas")
        await browser.close()
    return results


# ---------------------------------------------------------------------------
# Build OfficialRow list
# ---------------------------------------------------------------------------

_REGION_PREFIX_RE = re.compile(r"^Regi(?:ó|o)n\s+", re.IGNORECASE)


def _region_canonical(servvel_region: str) -> str:
    """Strip 'Región de/del' prefix and title-case, matching seed/data.py names."""
    raw = servvel_region.strip()
    no_prefix = _REGION_PREFIX_RE.sub("", raw)
    no_prefix = re.sub(r"^(?:de(?:l?)\s+|Metropolitana\s+de\s+)", "", no_prefix, flags=re.IGNORECASE)
    return no_prefix.strip().title()


def _build_row(d: dict) -> OfficialRow:
    prm_id = d["prmId"]
    name = canonicalize(d["name"])
    warnings: list[str] = []

    region = d.get("region")
    region_canonical = _region_canonical(region) if region else None
    district = d.get("district")
    party = d.get("party")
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

    jurisdiction = f"Distrito {district}" if district else ""
    if region_canonical:
        jurisdiction = f"{jurisdiction} - {region_canonical}" if jurisdiction else region_canonical

    social_parts: list[str] = []
    for k in ("twitter", "facebook", "instagram", "youtube", "tiktok"):
        v = d.get("socials", {}).get(k)  # type: ignore[union-attr]
        if v:
            social_parts.append(f"{k}={v}")
    socials = ";".join(social_parts)

    notes_parts: list[str] = []
    periods = d.get("periods", [])
    if periods:
        notes_parts.append(f"periods={','.join(periods)}")
    if d.get("communes"):
        notes_parts.append(f"communes={','.join(d['communes'])}")  # type: ignore[arg-type]

    if not d.get("photo_url"):
        warnings.append("no photo")
    if not d.get("email"):
        warnings.append("no email")
    if not district:
        warnings.append("no district")
    if not region:
        warnings.append("no region")

    return OfficialRow(
        full_name=name,
        office_code=OFFICE_DIPUTADO,
        region_name=region_canonical,
        district=district if district else None,
        jurisdiction=jurisdiction,
        photo_url=d.get("photo_url"),  # type: ignore[arg-type]
        email=d.get("email"),  # type: ignore[arg-type]
        party_abbreviation=party_abbrev,
        term_start_date=TERM_START,
        term_end_date=TERM_END,
        source_url=FICHA_URL.format(prmId=prm_id),
        socials=socials,
        source_id=f"camara:{prm_id}",
        notes=";".join(notes_parts),
        warnings=warnings,
    )


def scrape() -> list[OfficialRow]:
    return asyncio.run(_scrape_async())


async def _scrape_async() -> list[OfficialRow]:
    log.info("fetching Camara.cl directory")
    directory = await fetch_directory()
    if not directory:
        return []
    log.info("fetching per-diputado fichas")
    fichas = await fetch_fichas(directory)
    log.info(f"  {len(fichas)} fichas fetched")
    rows = [_build_row(d) for d in fichas]
    return rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = scrape()
    print(f"\n=== {len(rows)} diputados ===")
    for r in rows[:5]:
        print(
            f"  {r.full_name:45s} dist={r.district} region={r.region_name} party={r.party_abbreviation} "
            f"email={r.email} photo={'Y' if r.photo_url else 'N'}"
        )
    print("\n=== Last 3 ===")
    for r in rows[-3:]:
        print(
            f"  {r.full_name:45s} dist={r.district} region={r.region_name} party={r.party_abbreviation} "
            f"email={r.email} photo={'Y' if r.photo_url else 'N'}"
        )
    missing_email = sum(1 for r in rows if not r.email)
    missing_photo = sum(1 for r in rows if not r.photo_url)
    missing_party = sum(1 for r in rows if not r.party_abbreviation)
    print(f"\n{missing_email} sin email, {missing_photo} sin foto, {missing_party} sin partido")
    no_district = sum(1 for r in rows if not r.district)
    print(f"{no_district} sin distrito")
    # Party distribution
    from collections import Counter
    parties = Counter(r.party_abbreviation for r in rows)
    print("\nTop 10 partidos:")
    for p, c in parties.most_common(10):
        print(f"  {p or '(none)'}: {c}")
