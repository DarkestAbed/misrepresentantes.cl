"""Dummy data source: reads bundled JSON fixtures."""
from __future__ import annotations

import json
from pathlib import Path

from app.seed.sources.base import DataSource, register

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load(name: str) -> list[dict]:
    path = FIXTURES_DIR / name
    with path.open(encoding="utf-8") as fh:
        result: list[dict] = json.load(fh)
        return result


@register("dummy")
class DummyDataSource:
    """Returns seed data from bundled JSON fixtures."""

    def regions(self) -> list[dict]:
        return _load("regions.json")

    def provinces(self) -> list[dict]:
        return _load("provinces.json")

    def communes(self) -> list[dict]:
        return _load("communes.json")

    def offices(self) -> list[dict]:
        return _load("offices.json")

    def parties(self) -> list[dict]:
        return _load("parties.json")

    def pacts(self) -> list[dict]:
        return _load("pacts.json")

    def representatives(self) -> list[dict]:
        return _load("representatives.json")
