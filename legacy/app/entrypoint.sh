#!/usr/bin/env bash
# Container entrypoint: wait for DB, run migrations, optionally seed, then exec uvicorn.
set -euo pipefail

: "${DB_HOST:=db}"
: "${DB_PORT:=3306}"
: "${DB_USER:=app}"
: "${DB_PASSWORD:=apppw}"
: "${DB_NAME:=misrepresentantes}"

echo "Waiting for MySQL at ${DB_HOST}:${DB_PORT}…"
for i in $(seq 1 60); do
  if nc -z "${DB_HOST}" "${DB_PORT}" 2>/dev/null; then
    echo "MySQL is reachable."
    break
  fi
  sleep 1
done

if ! nc -z "${DB_HOST}" "${DB_PORT}" 2>/dev/null; then
  echo "MySQL did not become reachable in time." >&2
  exit 1
fi

echo "Running alembic upgrade head…"
alembic upgrade head

if [ "${RUN_SEED:-true}" != "false" ]; then
  echo "Running seed (RUN_SEED=${RUN_SEED:-true}, SEED_SOURCE=${SEED_SOURCE:-dummy})…"
  python -m app.seed.runner || {
    echo "Seed failed." >&2
    exit 1
  }
fi

echo "Starting uvicorn…"
exec "$@"
