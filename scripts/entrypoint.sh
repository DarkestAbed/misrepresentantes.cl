#!/bin/sh
set -e

SEED_DB="/srv/misrepresentantes.db"
TARGET_DB="/data/misrepresentantes.db"
# Hash of the shipped DB that TARGET_DB was copied from.
STAMP="/data/misrepresentantes.db.source-sha256"

# Local Docker Compose only (production runs Dockerfile.prod without a volume).
# The DB holds only published content (no user data), so a new image's DB
# replaces the one on the volume. Restarting the same image keeps it.
if [ -f "$SEED_DB" ]; then
    SEED_SHA="$(sha256sum "$SEED_DB" | cut -d' ' -f1)"
    CURRENT_SHA="$(cat "$STAMP" 2>/dev/null || true)"
    if [ ! -f "$TARGET_DB" ] || [ "$SEED_SHA" != "$CURRENT_SHA" ]; then
        echo "Installing shipped database (sha256 ${SEED_SHA}) at $TARGET_DB."
        cp "$SEED_DB" "$TARGET_DB.tmp"
        mv "$TARGET_DB.tmp" "$TARGET_DB"
        echo "$SEED_SHA" > "$STAMP"
    else
        echo "Database at $TARGET_DB is current (sha256 ${SEED_SHA})."
    fi
elif [ -f "$TARGET_DB" ]; then
    echo "No shipped database; using existing database at $TARGET_DB."
else
    echo "No database found at $TARGET_DB and no shipped database at $SEED_DB."
    echo "A new, empty database will be created by Alembic migrations."
fi

echo "Running migrations..."
uv run --no-group dev alembic upgrade head

echo "Starting server..."
exec uv run --no-group dev uvicorn misrepresentantes.main:app --host 0.0.0.0 --port "${PORT:-8000}" "$@"
