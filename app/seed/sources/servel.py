"""Stub Servel data source.

This is the integration point for a real Servel fetcher. The v1 implementation
raises NotImplementedError; the contract is fixed so the runner does not need
to change when the fetcher is implemented.

When implementing, point at https://www.servel.cl/datos-abiertos/ and parse the
relevant CSV/XLSX files into the same dict shape the dummy source produces.
"""
from __future__ import annotations

from app.seed.sources.base import DataSource, register


class ServelSourceNotImplemented(NotImplementedError):
    """Raised when a Servel method is called before the fetcher is implemented."""


@register("servel")
class ServelDataSource:
    """Stub for the future Servel fetcher. Methods raise until implemented."""

    def regions(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.regions is not implemented yet. "
            "Point at https://www.servel.cl/datos-abiertos/."
        )

    def provinces(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.provinces is not implemented yet."
        )

    def communes(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.communes is not implemented yet."
        )

    def offices(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.offices is not implemented yet."
        )

    def parties(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.parties is not implemented yet."
        )

    def pacts(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.pacts is not implemented yet."
        )

    def representatives(self) -> list[dict]:
        raise ServelSourceNotImplemented(
            "ServelDataSource.representatives is not implemented yet."
        )
