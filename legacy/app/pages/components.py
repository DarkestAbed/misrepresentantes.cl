"""Shared HTML rendering for the FastHTML pages.

We don't pull in the full FastHTML component system for layout — we render small
HTML strings and let the page modules compose them. This keeps the code testable
and avoids dependencies on the (still-evolving) FastHTML Python DSL.
"""
from __future__ import annotations

from html import escape
from typing import Iterable, Optional

CSS = """
:root {
  --bg: #0f172a;
  --bg-2: #1e293b;
  --fg: #f1f5f9;
  --fg-2: #94a3b8;
  --accent: #38bdf8;
  --accent-2: #0ea5e9;
  --warn: #f59e0b;
  --good: #10b981;
  --bad: #ef4444;
  --card: #1e293b;
  --border: #334155;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--fg);
  line-height: 1.5;
}
.container { max-width: 1100px; margin: 0 auto; padding: 1.5rem; }
header.site {
  background: var(--bg-2);
  border-bottom: 1px solid var(--border);
  padding: 1rem 1.5rem;
  display: flex; align-items: center; justify-content: space-between;
}
header.site a { color: var(--accent); text-decoration: none; font-weight: 600; }
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1rem 1.25rem;
  margin-bottom: 1rem;
}
.card h3 { margin: 0 0 0.5rem 0; }
.muted { color: var(--fg-2); font-size: 0.9rem; }
.badge {
  display: inline-block; padding: 0.1rem 0.5rem; border-radius: 4px;
  background: var(--bg); color: var(--fg-2); font-size: 0.75rem;
  border: 1px solid var(--border); margin-right: 0.25rem; text-decoration: none;
}
.badge:hover { color: var(--accent); }
.tag-party { font-weight: 600; }
.office-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 1rem;
}
.office-section h2 { border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }
input[type="text"], button {
  font: inherit; padding: 0.5rem 0.75rem; border-radius: 6px;
  border: 1px solid var(--border); background: var(--bg); color: var(--fg);
}
button { background: var(--accent-2); border: none; color: white; cursor: pointer; }
button:hover { background: var(--accent); }
.modal-backdrop {
  position: fixed; inset: 0; background: rgba(0,0,0,0.7);
  display: flex; align-items: center; justify-content: center; z-index: 50;
}
.modal {
  background: var(--card); border: 1px solid var(--border);
  border-radius: 8px; padding: 1.5rem; max-width: 420px; width: 90%;
}
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; padding: 0.5rem; border-bottom: 1px solid var(--border); }
.bar { height: 8px; background: var(--bg); border-radius: 4px; overflow: hidden; margin-top: 0.25rem; }
.bar > span { display: block; height: 100%; background: var(--accent); }
.nav-tabs a { margin-right: 1rem; color: var(--fg-2); text-decoration: none; padding-bottom: 0.25rem; }
.nav-tabs a.active { color: var(--accent); border-bottom: 2px solid var(--accent); }
a { color: var(--accent); }
a:hover { color: var(--fg); }
"""


def page(title: str, body_html: str, extra_scripts: str = "", extra_body: str = "") -> str:
    """Render a complete HTML page."""
    scripts = ""
    if extra_scripts:
        scripts = f"<script>{extra_scripts}</script>"
    return (
        "<!doctype html>"
        '<html lang="es">'
        "<head>"
        f"<meta charset='utf-8'>"
        f"<title>{escape(title)}</title>"
        f"<style>{CSS}</style>"
        "</head>"
        "<body>"
        f"<header class='site'><a href='/'>misrepresentantes.cl</a>"
        "<span class='muted'> · plataforma informativa de representantes electos</span></header>"
        f"<div class='container'>{body_html}</div>"
        f"{extra_body}"
        f"{scripts}"
        "</body></html>"
    )


def link(text: str, href: str, **attrs: str) -> str:
    attr_str = " ".join(f'{k}="{escape(v)}"' for k, v in attrs.items())
    if attr_str:
        return f"<a href='{escape(href)}' {attr_str}>{escape(text)}</a>"
    return f"<a href='{escape(href)}'>{escape(text)}</a>"


def card(html: str) -> str:
    return f"<section class='card'>{html}</section>"


def table(headers: Iterable[str], rows: Iterable[Iterable[str]]) -> str:
    th = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(f"<td>{cell}</td>" for cell in r) + "</tr>"
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def nav_tabs(links: list[tuple[str, str, bool]], base_class: str = "nav-tabs") -> str:
    inner = "".join(
        f"<a href='{escape(href)}' class='{'active' if active else ''}'>{escape(label)}</a>"
        for label, href, active in links
    )
    return f"<nav class='{base_class}'>{inner}</nav>"


def pct(value: int, total: int) -> str:
    if total <= 0:
        return "<div class='bar'><span style='width:0%'></span></div>"
    p = max(0, min(100, round(value * 100 / total)))
    return f"<div class='bar'><span style='width:{p}%'></span></div><span class='muted'>{p}%</span>"
