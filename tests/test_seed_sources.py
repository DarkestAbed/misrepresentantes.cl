"""Dummy and stub data source tests."""
from __future__ import annotations

import pytest

from app.seed.sources.base import SOURCE_REGISTRY, get_source, register
from app.seed.sources.dummy import DummyDataSource, FIXTURES_DIR
from app.seed.sources.servel import ServelDataSource, ServelSourceNotImplemented


def test_registry_has_dummy_and_servel():
    assert "dummy" in SOURCE_REGISTRY
    assert "servel" in SOURCE_REGISTRY


def test_get_source_unknown_raises():
    with pytest.raises(ValueError):
        get_source("nope")


def test_get_source_dummy_returns_instance():
    src = get_source("dummy")
    assert isinstance(src, DummyDataSource)


def test_dummy_returns_nonempty_lists():
    src = DummyDataSource()
    assert len(src.regions()) == 16
    assert len(src.provinces()) > 0
    assert len(src.communes()) > 0
    assert len(src.offices()) == 6
    assert len(src.parties()) > 0
    assert len(src.pacts()) > 0
    assert len(src.representatives()) > 0


def test_dummy_fixtures_dir_exists():
    assert FIXTURES_DIR.is_dir()


def test_servel_methods_raise():
    src = ServelDataSource()
    for method in (
        src.regions,
        src.provinces,
        src.communes,
        src.offices,
        src.parties,
        src.pacts,
        src.representatives,
    ):
        with pytest.raises(ServelSourceNotImplemented):
            method()


def test_register_decorator_registers_class():
    @register("test-only-registration")
    class _T:
        def regions(self): return []
        def provinces(self): return []
        def communes(self): return []
        def offices(self): return []
        def parties(self): return []
        def pacts(self): return []
        def representatives(self): return []

    try:
        assert "test-only-registration" in SOURCE_REGISTRY
        assert get_source("test-only-registration") is not None
    finally:
        SOURCE_REGISTRY.pop("test-only-registration", None)
