"""Home page: age gate + comuna selector."""
from typing import Any, Optional
from fastapi import Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import get_settings
from app.pages.components import card, page
from app.security.age_gate import is_age_verified, set_age_cookie

AGE_MODAL = """
<div class="modal-backdrop" data-testid="age-gate">
  <div class="modal">
    <p class="muted">Esta plataforma contiene información sobre representantes electos
    y puede incluir contenido sensible desde el punto de vista político.</p>
    <p>¿Confirmas que tienes 18 años o más?</p>
    <form method="post" action="/age-gate" style="margin-top:1rem">
      <input type="hidden" name="next" value="{next}">
      <input type="hidden" name="confirm" value="1">
      <button type="submit">Sí, soy mayor de 18 años</button>
    </form>
  </div>
</div>
"""

COMUNA_SCRIPT = """
(function() {
  const input = document.getElementById('comuna-input');
  const list = document.getElementById('comuna-suggestions');
  if (!input || !list) return;
  let timer = null;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (q.length < 1) { list.innerHTML = ''; return; }
    timer = setTimeout(async () => {
      const r = await fetch('/api/comunas?q=' + encodeURIComponent(q));
      const data = await r.json();
      list.innerHTML = data.map(c =>
        '<a class="badge" href="/comuna/' + c.slug + '">' + c.name + '</a>'
      ).join(' ');
    }, 150);
  });
})();
"""


def home_get(request: Request) -> HTMLResponse:
    settings = get_settings()
    if not is_age_verified(request, settings.app_secret):
        body = card("<p>Acceso restringido a mayores de 18 años.</p>")
        return HTMLResponse(
            page("misrepresentantes.cl", body, extra_body=AGE_MODAL.format(next="/"))
        )

    body = card(
        "<p>Busca tu comuna para ver a todos tus representantes electos: "
        "diputados, senadores, alcalde, concejales, gobernador regional y "
        "consejeros regionales.</p>"
        "<form id='comuna-form' onsubmit='event.preventDefault();'>"
        "<input type='text' name='q' id='comuna-input' "
        "placeholder='Escribe el nombre de tu comuna…' autocomplete='off'>"
        "</form>"
        "<div id='comuna-suggestions' class='muted' style='margin-top:1rem'></div>"
    )
    return HTMLResponse(page("misrepresentantes.cl", body, extra_scripts=COMUNA_SCRIPT))


def age_gate_post(next_path: Optional[str]) -> Response:
    settings = get_settings()
    target = next_path if next_path and next_path.startswith("/") else "/"
    response = RedirectResponse(url=target, status_code=303)
    set_age_cookie(response, settings.app_secret)
    return response


def register(app: Any) -> None:
    @app.get("/")
    def _home(request: Request) -> HTMLResponse:
        return home_get(request)

    @app.post("/age-gate")
    def _age_gate(next: str = Form(default="/"), confirm: str = Form(default="0")) -> Response:
        return age_gate_post(next)
