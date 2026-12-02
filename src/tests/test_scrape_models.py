"""Privacy guard: RUTs (Chilean national IDs) must never enter the scrape pipeline.

The decidechile.cl senator enrichment API — removed from senado.py — returned
RUTs alongside public contact data. These tests pin that removal so a future
"wire it back up" change cannot slip through review.
"""

from __future__ import annotations

from dataclasses import fields

from scripts.scrape_sources import models


def test_no_rut_field_in_official_row() -> None:
    names = (f.name for f in fields(models.OfficialRow))
    assert not [n for n in names if "rut" in n.lower()]


def test_no_rut_column_in_csv_output() -> None:
    assert not [col for col in models.CSV_COLUMNS if "rut" in col.lower()]


def test_no_rut_value_in_default_state() -> None:
    row = models.OfficialRow(full_name="Test Person", office_code="ALCALDE")
    for value in vars(row).values():
        assert "rut" not in str(value).lower()
