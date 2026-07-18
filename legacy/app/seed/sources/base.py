"""Seed data sources: pluggable interface for dummy or Servel data."""
from typing import Protocol, runtime_checkable


@runtime_checkable
class DataSource(Protocol):  # pragma: no cover
    """Contract for any seed data source.

    Methods return plain dicts whose shape matches the corresponding fixture JSON
    in app/seed/fixtures. The runner is responsible for converting those dicts
    into SQLModel rows and persisting them.
    """

    def regions(self) -> list[dict]: ...
    def provinces(self) -> list[dict]: ...
    def communes(self) -> list[dict]: ...
    def offices(self) -> list[dict]: ...
    def parties(self) -> list[dict]: ...
    def pacts(self) -> list[dict]: ...
    def representatives(self) -> list[dict]: ...


SOURCE_REGISTRY: dict[str, type] = {}


def register(name: str):
    """Decorator to register a DataSource implementation under a name."""

    def _decorator(cls: type) -> type:
        SOURCE_REGISTRY[name] = cls
        return cls

    return _decorator


def get_source(name: str) -> DataSource:
    if name not in SOURCE_REGISTRY:
        raise ValueError(
            f"Unknown seed source '{name}'. Available: {sorted(SOURCE_REGISTRY)}"
        )
    return SOURCE_REGISTRY[name]()
