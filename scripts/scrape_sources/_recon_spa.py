"""Quick reconnaissance script for elecciones.servel.cl.

This is not part of the production scraper. It opens the SPA, navigates to
the Alcalde results for one commune, and dumps the page HTML so we can
understand the structure before building the real parser.
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

CACHE_DIR = Path(__file__).resolve().parents[2] / "scrape_data" / ".cache" / "recon"


async def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            locale="es-CL",
        )
        page = await ctx.new_page()
        await page.goto("https://elecciones.servel.cl/", wait_until="networkidle", timeout=60_000)
        await page.wait_for_timeout(2000)
        # Dump the initial page
        await page.screenshot(path=str(CACHE_DIR / "home.png"), full_page=True)
        html = await page.content()
        (CACHE_DIR / "home.html").write_text(html, encoding="utf-8")
        print(f"home page title: {await page.title()!r}, html size: {len(html)}")

        # Try to find an office selector
        for selector in [
            "a:has-text('Alcalde')",
            "button:has-text('Alcalde')",
            "a:has-text('ALCALDE')",
            "a:has-text('Municipal')",
            "nav a",
            "header a",
        ]:
            try:
                el = page.locator(selector).first
                if await el.count():
                    print(f"  found {selector!r}: {(await el.inner_text())[:80]!r}")
            except Exception as e:  # noqa: BLE001
                print(f"  {selector!r} error: {e}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
