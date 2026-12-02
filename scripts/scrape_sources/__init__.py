"""Per-source scrapers for Chilean elected-official data.

Each module exposes a `scrape(...)` coroutine (or sync function) that returns a
list of `OfficialRow` instances. The orchestrator (`scripts/scrape_officials.py`)
invokes the per-source scrapers and merges the results.
"""
