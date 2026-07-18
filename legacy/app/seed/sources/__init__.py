"""Datasets exposed by the seed sources package."""
from app.seed.sources.base import SOURCE_REGISTRY, DataSource, get_source, register
from app.seed.sources.dummy import DummyDataSource  # noqa: F401  (registers itself)
from app.seed.sources.servel import ServelDataSource  # noqa: F401  (registers itself)

__all__ = ["DataSource", "SOURCE_REGISTRY", "get_source", "register"]
