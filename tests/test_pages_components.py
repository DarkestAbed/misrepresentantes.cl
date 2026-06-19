"""Tests for the shared page component helpers."""
from __future__ import annotations

from app.pages.components import card, link, nav_tabs, page, pct, table


def test_page_includes_title_and_css():
    html = page("Mi título", "<p>contenido</p>")
    assert "Mi título" in html
    assert ":root" in html
    assert "<p>contenido</p>" in html
    assert "</html>" in html


def test_page_appends_extra_scripts():
    html = page("x", "", extra_scripts="console.log(1)")
    assert "console.log(1)" in html


def test_page_appends_extra_body():
    html = page("x", "", extra_body="<div>extra</div>")
    assert "<div>extra</div>" in html


def test_link_returns_anchor():
    assert "<a href='/x'>txt</a>" in link("txt", "/x")


def test_link_includes_attrs():
    html = link("txt", "/x", **{"class": "y"})
    assert 'class="y"' in html


def test_card_wraps_in_section():
    out = card("<p>hi</p>")
    assert out.startswith("<section class='card'>")
    assert out.endswith("</section>")


def test_table_renders_rows():
    out = table(["A", "B"], [["1", "2"], ["3", "4"]])
    assert "<th>A</th>" in out
    assert "<td>1</td>" in out
    assert "<td>4</td>" in out


def test_nav_tabs_active_class():
    out = nav_tabs([("X", "/x", True), ("Y", "/y", False)])
    assert "class='active'" in out
    assert "href='/y'" in out


def test_pct_with_zero_total():
    assert "width:0%" in pct(0, 0)


def test_pct_with_positive():
    out = pct(5, 10)
    assert "width:50%" in out
    assert "50%" in out


def test_pct_caps_at_100():
    out = pct(20, 5)
    assert "width:100%" in out
