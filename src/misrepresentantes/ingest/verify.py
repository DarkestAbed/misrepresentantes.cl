"""Check that a database holds the dataset this code ships with.

Used three ways:

* `/health` calls `release_problem()` so a deploy serving empty or stale data
  never turns healthy.
* The production Docker build runs `verify-data` and fails on a problem, so an
  image with a DB that was not rebuilt after a data or schema change is never
  produced.
* A test runs the same check on the committed `misrepresentantes.db`.

Run from the project root (it reads `alembic.ini` there):
`uv run verify-data [path/to/db]`
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, select

from misrepresentantes.ingest.loader import GEOGRAPHY_CSV, OFFICIALS_CSV, data_version
from misrepresentantes.models import DataRelease


@lru_cache(maxsize=1)
def expected_data_version() -> str:
    """Version of the dataset packaged with this code."""
    return data_version(GEOGRAPHY_CSV, OFFICIALS_CSV)


def current_release(session: Session) -> DataRelease | None:
    return session.scalar(select(DataRelease).order_by(col(DataRelease.id).desc()).limit(1))


def release_problem(session: Session) -> str | None:
    """None if the DB holds the packaged dataset, else what is wrong."""
    try:
        release = current_release(session)
    except SQLAlchemyError:
        return "database schema is missing or outdated"
    if release is None:
        return "database holds no data release; run `uv run load-data`"
    if release.version != expected_data_version():
        return (
            f"database holds data release {release.version}, "
            f"code ships {expected_data_version()}; rebuild it with `uv run load-data`"
        )
    return None


def head_revision(alembic_ini: Path) -> str | None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(Config(str(alembic_ini))).get_current_head()


def verify(engine: Engine, alembic_ini: Path) -> list[str]:
    """All problems found; empty when the DB is ready to ship."""
    problems: list[str] = []
    with Session(engine) as session:
        try:
            revision = session.scalar(text("SELECT version_num FROM alembic_version"))
        except SQLAlchemyError:
            revision = None
        head = head_revision(alembic_ini)
        if revision != head:
            problems.append(
                f"database is at migration {revision}, head is {head}; "
                "run `uv run alembic upgrade head && uv run load-data`"
            )
        problem = release_problem(session)
        if problem:
            problems.append(problem)
    return problems


def main() -> None:
    root = Path.cwd()
    db = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "misrepresentantes.db"
    if not db.is_file():
        sys.exit(f"verify-data: {db} does not exist")
    if not (root / "alembic.ini").is_file():
        sys.exit("verify-data: run it from the project root (alembic.ini not found)")
    engine = create_engine(f"sqlite:///file:{db.resolve()}?mode=ro&uri=true")
    problems = verify(engine, root / "alembic.ini")
    engine.dispose()
    if problems:
        for problem in problems:
            print(f"verify-data: {problem}", file=sys.stderr)
        sys.exit(1)
    print(f"verify-data: {db} is ready (data release {expected_data_version()})")


if __name__ == "__main__":
    main()
