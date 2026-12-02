"""Shared HTML components and styles."""

from __future__ import annotations

from collections.abc import Iterable
from html import escape

CSS = """
:root {
  --bg: #ffffff;
  --fg: #111111;
  --fg-2: #555555;
  --fg-3: #888888;
  --border: #dddddd;
  --accent: #0066cc;
  --accent-hover: #004499;
  --card-bg: #f9f9f9;
  --placeholder-bg: #e5e5e5;
}
body.dark {
  --bg: #111111;
  --fg: #eeeeee;
  --fg-2: #bbbbbb;
  --fg-3: #888888;
  --border: #333333;
  --accent: #4aa3ff;
  --accent-hover: #7bbdff;
  --card-bg: #1a1a1a;
  --placeholder-bg: #2a2a2a;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  background: var(--bg);
  color: var(--fg);
  line-height: 1.5;
}
header.site {
  border-bottom: 1px solid var(--border);
  padding: 1rem 1.5rem;
}
header.site .inner {
  max-width: 900px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}
header.site .brand {
  flex: 0 0 95%;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}
header.site a.logo {
  color: var(--fg);
  text-decoration: none;
  font-weight: 700;
  font-size: 1.25rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
header.site .tagline {
  color: var(--fg-2);
  font-size: 0.9rem;
}
.theme-toggle {
  background: transparent;
  border: 1px solid var(--border);
  color: var(--fg);
  border-radius: 4px;
  padding: 0.4rem 0.6rem;
  cursor: pointer;
  font-size: 0.9rem;
  line-height: 1;
  flex-shrink: 0;
}
.theme-toggle:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: transparent;
}
.container {
  max-width: 900px;
  margin: 0 auto;
  padding: 1.5rem;
}
h1, h2, h3 { margin: 0 0 0.75rem 0; line-height: 1.2; }
p { margin: 0 0 1rem 0; }
a { color: var(--accent); text-decoration: none; }
a:hover { color: var(--accent-hover); text-decoration: underline; }
.card {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 1rem;
  margin-bottom: 1rem;
}
.search-form {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
input[type="text"] {
  width: 100%;
  font: inherit;
  padding: 0.6rem 0.75rem;
  border: 1px solid var(--border);
  border-radius: 4px;
}
button {
  font: inherit;
  padding: 0.6rem 1rem;
  border: none;
  border-radius: 4px;
  background: var(--accent);
  color: #ffffff;
  cursor: pointer;
}
button:hover { background: var(--accent-hover); }
.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.suggestion {
  display: inline-block;
  padding: 0.35rem 0.6rem;
  border: 1px solid var(--border);
  border-radius: 4px;
  color: var(--fg-2);
  text-decoration: none;
  font-size: 0.9rem;
}
.suggestion:hover {
  border-color: var(--accent);
  color: var(--accent);
}
.accordion-trigger {
  display: flex;
  align-items: center;
  width: 100%;
  padding: 0.75rem 0;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--fg);
  font: inherit;
  font-size: 1.15rem;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}
.accordion-trigger:hover {
  background: rgba(74, 163, 255, 0.1);
}
.accordion-trigger::before {
  content: "▶";
  display: inline-block;
  margin-right: 0.6rem;
  font-size: 0.85rem;
  transition: transform 0.2s;
  color: var(--fg-3);
}
.accordion-trigger[aria-expanded="true"]::before {
  transform: rotate(90deg);
}
.accordion-panel {
  display: block;
}
body.has-js .accordion-panel {
  display: none;
}
body.has-js .accordion-panel.open {
  display: block;
}
.search-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
}
.autocomplete {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 4px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
  max-height: 320px;
  overflow-y: auto;
  z-index: 100;
}
.autocomplete[hidden] {
  display: none;
}
.autocomplete-item {
  display: block;
  padding: 0.6rem 0.75rem;
  color: var(--fg);
  text-decoration: none;
  cursor: pointer;
  border-bottom: 1px solid var(--border);
}
.autocomplete-item:last-child {
  border-bottom: none;
}
.autocomplete-item:hover,
.autocomplete-item.active {
  background: rgba(74, 163, 255, 0.15);
  color: var(--accent);
}
.autocomplete-empty,
.autocomplete-loading {
  padding: 0.6rem 0.75rem;
  color: var(--fg-2);
  font-size: 0.9rem;
}
.rep-card {
  display: flex;
  gap: 1rem;
  align-items: flex-start;
  min-width: 0;
}
.rep-avatar {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--placeholder-bg);
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--fg-3);
  font-size: 0.7rem;
  text-align: center;
  overflow: hidden;
}
.rep-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.rep-body {
  flex: 1;
  min-width: 0;
  overflow-wrap: break-word;
  word-wrap: break-word;
}
.rep-name {
  font-weight: 600;
  font-size: 1.1rem;
  margin-bottom: 0.25rem;
}
.rep-geo {
  color: var(--fg-2);
  font-size: 0.95rem;
  margin-bottom: 0.25rem;
}
.rep-meta {
  color: var(--fg-3);
  font-size: 0.9rem;
  margin-bottom: 0.25rem;
}
.rep-party {
  font-weight: 600;
}
.rep-email {
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}
.rep-email a {
  overflow-wrap: break-word;
  word-wrap: break-word;
}
.rep-social {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  font-size: 0.85rem;
}
.empty {
  color: var(--fg-2);
  font-style: italic;
}
.muted,
.rep-pacto {
  color: var(--fg-2);
}
.commune-meta {
  color: var(--fg-2);
  margin-top: -0.5rem;
}
.group {
  border: 2px solid var(--border);
  border-radius: 8px;
  padding: 0.75rem 1.25rem 1rem 1.25rem;
  margin-bottom: 1.5rem;
  background: var(--bg);
}
.group h2 {
  margin: 0;
  padding: 0;
  font-size: 1.15rem;
  color: var(--fg);
}
.group-cards {
  display: grid;
  gap: 1rem;
  min-width: 0;
}
footer.site {
  border-top: 1px solid var(--border);
  padding: 1rem 1.5rem;
  margin-top: 2rem;
}
footer.site .inner {
  max-width: 900px;
  margin: 0 auto;
  color: var(--fg-3);
  font-size: 0.85rem;
}
@media (max-width: 600px) {
  .container { padding: 1rem; }
  .rep-card { gap: 0.75rem; }
  .rep-avatar { width: 48px; height: 48px; }
  header.site .brand { flex: 1 1 auto; }
}
"""

AVATAR_SVG = """
<svg viewBox="0 0 64 64" width="64" height="64" xmlns="http://www.w3.org/2000/svg">
  <circle cx="32" cy="32" r="32" fill="#e5e5e5"/>
  <circle cx="32" cy="24" r="12" fill="#bbbbbb"/>
  <path d="M10 56c0-12 10-20 22-20s22 8 22 20" fill="#bbbbbb"/>
</svg>
"""


def theme_script() -> str:
    return """
(function() {
  const STORAGE_KEY = 'misrep-theme';
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;

  function getSaved() {
    try { return localStorage.getItem(STORAGE_KEY); } catch (e) { return null; }
  }
  function setSaved(value) {
    try { localStorage.setItem(STORAGE_KEY, value); } catch (e) {}
  }
  function applyTheme(theme) {
    if (theme === 'dark') document.body.classList.add('dark');
    else document.body.classList.remove('dark');
    btn.setAttribute('aria-label', theme === 'dark' ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro');
    btn.textContent = theme === 'dark' ? '☀' : '☾';
  }

  let theme = getSaved();
  if (!theme) {
    theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  applyTheme(theme);

  btn.addEventListener('click', function() {
    const next = document.body.classList.contains('dark') ? 'light' : 'dark';
    setSaved(next);
    applyTheme(next);
  });
})();
"""


def page(title: str, body_html: str, extra_scripts: str = "") -> str:
    scripts = f"<script>{theme_script()} {extra_scripts}</script>"
    return (
        "<!doctype html>"
        '<html lang="es">'
        "<head>"
        "<meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{escape(title)}</title>"
        f"<style>{CSS}</style>"
        "</head>"
        "<body>"
        "<header class='site'><div class='inner'>"
        "<div class='brand'>"
        "<a href='/' class='logo'>Mis Representantes</a>"
        "<span class='tagline'>Información pública de representantes electos en Chile</span>"
        "</div>"
        "<button id='theme-toggle' class='theme-toggle' type='button' aria-label='Cambiar tema'>☾</button>"
        "</div></header>"
        f"<main class='container'>{body_html}</main>"
        "<footer class='site'><div class='inner'>"
        "Mis Representantes · Datos de ejemplo para fines informativos"
        "</div></footer>"
        f"{scripts}"
        "</body></html>"
    )


def search_input() -> str:
    return (
        "<form class='search-form' method='get' action='/comuna/buscar'>"
        "<div class='search-wrap'>"
        "<input type='text' name='q' id='comuna-input' placeholder='Escribe el nombre de tu comuna…' "
        "autocomplete='off' required data-autocomplete-url='/api/comunas' aria-autocomplete='list' aria-controls='autocomplete'>"
        "<div id='autocomplete' class='autocomplete' role='listbox' hidden></div>"
        "</div>"
        "<button type='submit'>Buscar</button>"
        "</form>"
    )


def autocomplete_item(name: str, slug: str, active: bool = False) -> str:
    cls = "autocomplete-item" + (" active" if active else "")
    return (
        f"<a class='{cls}' href='/comuna/{escape(slug)}' role='option' data-slug='{escape(slug)}'>"
        f"{escape(name)}"
        "</a>"
    )


def search_autocomplete_script() -> str:
    return """
(function() {
  const input = document.getElementById('comuna-input');
  if (!input) return;
  const url = input.dataset.autocompleteUrl;
  const box = document.getElementById('autocomplete');
  if (!url || !box) return;

  let debounceTimer = null;
  let activeIndex = -1;
  let items = [];

  function closeBox() {
    box.hidden = true;
    box.innerHTML = '';
    activeIndex = -1;
    items = [];
  }

  function renderOptions(data) {
    box.innerHTML = '';
    activeIndex = -1;
    if (!data.length) {
      box.innerHTML = "<div class='autocomplete-empty'>No se encontraron comunas</div>";
      box.hidden = false;
      items = [];
      return;
    }
    items = data.map(function(c) {
      const el = document.createElement('a');
      el.className = 'autocomplete-item';
      el.href = '/comuna/' + encodeURIComponent(c.slug);
      el.textContent = c.name;
      el.setAttribute('role', 'option');
      el.addEventListener('click', function(ev) {
        ev.preventDefault();
        window.location.href = el.href;
      });
      box.appendChild(el);
      return el;
    });
    box.hidden = false;
  }

  function updateActive() {
    items.forEach(function(el, idx) {
      if (idx === activeIndex) {
        el.classList.add('active');
        el.setAttribute('aria-selected', 'true');
        el.scrollIntoView({ block: 'nearest' });
      } else {
        el.classList.remove('active');
        el.removeAttribute('aria-selected');
      }
    });
  }

  function fetchSuggestions(q) {
    if (!q) { closeBox(); return; }
    box.innerHTML = "<div class='autocomplete-loading'>Buscando…</div>";
    box.hidden = false;
    fetch(url + '?q=' + encodeURIComponent(q))
      .then(function(r) { return r.json(); })
      .then(function(data) { renderOptions(data); })
      .catch(function() { closeBox(); });
  }

  input.addEventListener('input', function() {
    clearTimeout(debounceTimer);
    const q = input.value.trim();
    if (!q) { closeBox(); return; }
    debounceTimer = setTimeout(function() { fetchSuggestions(q); }, 200);
  });

  input.addEventListener('keydown', function(ev) {
    if (box.hidden) return;
    if (ev.key === 'ArrowDown') {
      ev.preventDefault();
      activeIndex = Math.min(activeIndex + 1, items.length - 1);
      updateActive();
    } else if (ev.key === 'ArrowUp') {
      ev.preventDefault();
      activeIndex = Math.max(activeIndex - 1, -1);
      updateActive();
    } else if (ev.key === 'Enter') {
      if (activeIndex >= 0 && items[activeIndex]) {
        ev.preventDefault();
        window.location.href = items[activeIndex].href;
      }
    } else if (ev.key === 'Escape') {
      closeBox();
      input.focus();
    }
  });

  document.addEventListener('click', function(ev) {
    if (!input.contains(ev.target) && !box.contains(ev.target)) {
      closeBox();
    }
  });
})();
"""


def accordion_script() -> str:
    return """
(function() {
  document.body.classList.add('has-js');
  const triggers = document.querySelectorAll('.accordion-trigger');

  triggers.forEach(function(trigger) {
    const panelId = trigger.getAttribute('aria-controls');
    const panel = panelId ? document.getElementById(panelId) : null;
    if (!panel) return;

    trigger.setAttribute('aria-expanded', 'false');
    panel.classList.remove('open');

    trigger.addEventListener('click', function() {
      const isOpen = panel.classList.contains('open');
      if (isOpen) {
        panel.classList.remove('open');
        trigger.setAttribute('aria-expanded', 'false');
      } else {
        panel.classList.add('open');
        trigger.setAttribute('aria-expanded', 'true');
      }
    });
  });
})();
"""


def avatar(photo_url: str | None) -> str:
    if photo_url:
        return (
            f"<div class='rep-avatar'>"
            f"<img src='{escape(photo_url)}' alt='Foto de representante' loading='lazy' onerror='this.outerHTML={repr(AVATAR_SVG)}'>"
            f"</div>"
        )
    return f"<div class='rep-avatar'>{AVATAR_SVG}</div>"


def representative_card(
    full_name: str,
    office_name: str,
    jurisdiction: str | None,
    party_name: str | None,
    pacto: str | None,
    email: str | None,
    term_text: str,
    photo_url: str | None,
    social_links: Iterable[str],
) -> str:
    geo_parts = [p for p in [office_name, jurisdiction] if p]
    geo_line = " · ".join(escape(p) for p in geo_parts)
    party = escape(party_name or "Independiente")
    if pacto:
        party += f" <span class='rep-pacto'>({escape(pacto)})</span>"
    email_html = (
        f"<a href='mailto:{escape(email)}'>{escape(email)}</a>"
        if email
        else "<span class='muted'>Sin correo publicado</span>"
    )
    social_html = " - ".join(social_links) if social_links else ""

    return (
        "<article class='card rep-card'>"
        f"{avatar(photo_url)}"
        "<div class='rep-body'>"
        f"<div class='rep-name'>{escape(full_name)}</div>"
        f"<div class='rep-geo'>{geo_line}</div>"
        f"<div class='rep-meta'>{party} · Período: {escape(term_text)}</div>"
        f"<div class='rep-email'>{email_html}</div>"
        f"<div class='rep-social'>{social_html}</div>"
        "</div>"
        "</article>"
    )


def group_section(title: str, cards_html: str, group_id: str) -> str:
    return (
        f"<section class='group'>"
        f"<h2>"
        f"<button type='button' class='accordion-trigger' aria-expanded='false' "
        f"aria-controls='panel-{escape(group_id)}' id='trigger-{escape(group_id)}'>"
        f"{escape(title)}"
        f"</button>"
        f"</h2>"
        f"<div id='panel-{escape(group_id)}' class='accordion-panel' role='region' "
        f"aria-labelledby='trigger-{escape(group_id)}'>"
        f"<div class='group-cards'>{cards_html}</div>"
        f"</div>"
        "</section>"
    )


def suggestion_link(name: str, slug: str) -> str:
    return f"<a class='suggestion' href='/comuna/{escape(slug)}'>{escape(name)}</a>"
