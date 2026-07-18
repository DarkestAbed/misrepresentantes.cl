# Mis Representantes

Plataforma informativa pública para consultar los representantes electos actualmente en ejercicio en Chile, según la comuna del usuario.

## Stack

- Python 3.13
- uv (gestión de dependencias)
- FastAPI (backend)
- FastHTML (frontend)
- SQLModel + SQLAlchemy (ORM)
- SQLite (base de datos)
- Alembic (migraciones)
- Docker + Docker Compose

## Estructura

```
.
├── src/misrepresentantes/     # Código fuente
│   ├── api/                   # Endpoints FastAPI
│   ├── pages/                 # Páginas FastHTML
│   ├── seed/                  # Datos sintéticos y generador
│   ├── models.py              # Modelos SQLModel
│   ├── schemas.py             # Esquemas Pydantic
│   ├── main.py                # Aplicación FastAPI
│   └── config.py              # Configuración
├── src/tests/                 # Tests pytest
├── alembic/                   # Migraciones
├── Dockerfile                 # Desarrollo con hot-reload
├── Dockerfile.prod            # Producción (Railway)
├── docker-compose.yml         # Desarrollo local
├── pyproject.toml
└── railway.json               # Configuración de Railway
```

## Desarrollo local

### Requisitos

- Docker + Docker Compose
- uv (opcional, para correr sin Docker)

### Con Docker Compose

```bash
cp .env.example .env
# Editar .env si es necesario

docker compose up --build
```

La aplicación estará disponible en http://localhost:8000.

### Sin Docker

```bash
cp .env.example .env
uv sync --dev
uv run alembic upgrade head
uv run python -m misrepresentantes.seed.generator
uv run uvicorn misrepresentantes.main:app --reload
```

## Datos sintéticos

Para llenar la base de datos con datos de ejemplo en desarrollo:

```bash
uv run python -m misrepresentantes.seed.generator
```

Solo funciona en entorno `local`. Genera 60 representantes (10 por cada uno de los 6 cargos) más comunas, provincias, regiones y partidos.

## Tests

```bash
uv run pytest
```

Cobertura mínima: 80%.

## Migraciones

```bash
# Crear nueva migración
uv run alembic revision --autogenerate -m "descripción"

# Aplicar migraciones
uv run alembic upgrade head
```

## Despliegue

El proyecto está configurado para desplegarse en Railway usando `Dockerfile.prod`. El volumen persistente de Railway debe montarse en `/data` para conservar la base de datos SQLite entre reinicios.
