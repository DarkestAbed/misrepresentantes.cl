#!/bin/sh
set -e

SEED_DB="/srv/misrepresentantes.db"
TARGET_DB="/data/misrepresentantes.db"

if [ ! -f "$TARGET_DB" ]; then
    if [ -f "$SEED_DB" ]; then
        echo "No database found at $TARGET_DB; initializing from seed database."
        cp "$SEED_DB" "$TARGET_DB"
    else
        echo "No database found at $TARGET_DB and no seed database at $SEED_DB."
        echo "A new database will be created by Alembic migrations."
    fi
else
    echo "Using existing database at $TARGET_DB."
fi

echo "Running migrations..."
uv run --no-group dev alembic upgrade head

echo "Starting server..."
exec uv run --no-group dev uvicorn misrepresentantes.main:app --host 0.0.0.0 --port "${PORT:-8000}" "$@"
