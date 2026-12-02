FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    PYTHONPATH=/srv/src

WORKDIR /srv

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --no-group dev --no-install-project

# Copy source code and the shipped database
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./
COPY misrepresentantes.db /srv/misrepresentantes.db

# Install project
RUN uv sync --no-group dev

# Copy entrypoint and ensure /data exists
COPY scripts/entrypoint.sh /srv/entrypoint.sh
RUN chmod +x /srv/entrypoint.sh
RUN mkdir -p /data

EXPOSE 8000

ENTRYPOINT ["/srv/entrypoint.sh"]
CMD ["--reload", "--reload-dir", "/srv/src"]
