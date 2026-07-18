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

# Copy source code
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./

# Install project
RUN uv sync --no-group dev

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "misrepresentantes.main:app", "--host", "0.0.0.0", "--port", "8000"]
