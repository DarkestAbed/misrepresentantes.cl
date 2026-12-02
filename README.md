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
│   ├── ingest/                # Carga de datos reales (geografía + autoridades)
│   ├── models.py              # Modelos SQLModel
│   ├── schemas.py             # Esquemas Pydantic
│   ├── main.py                # Aplicación FastAPI
│   └── config.py              # Configuración
├── src/tests/                 # Tests pytest
├── alembic/                   # Migraciones
├── scripts/                   # Scrapers, geografía y entrypoint de Docker Compose
├── docs/                      # Diseño del servicio en Railway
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

### Preparar la base de datos

La carga de datos es **local y ejecuta Python directamente**. Genera (o reemplaza) el contenido de `misrepresentantes.db` en la raíz del proyecto con las autoridades reales (ver [Datos](#datos)).

```bash
cp .env.example .env

# Crear/actualizar tablas y cargar los datos
uv run alembic upgrade head
uv run load-data
```

El archivo `misrepresentantes.db` resultante puede versionarse en Git y será empaquetado en las imágenes Docker.

### Con Docker Compose

```bash
# Asegúrate de haber generado misrepresentantes.db primero (ver arriba)
docker compose up --build
```

La aplicación estará disponible en http://localhost:8000.

Al iniciar, el script `scripts/entrypoint.sh` copia la base de datos empaquetada en la imagen a `/data/misrepresentantes.db` cuando el volumen no tiene una **o cuando la empaquetada cambió** (compara su hash SHA-256). Reiniciar la misma imagen conserva la base de datos del volumen.

### Sin Docker

```bash
cp .env.example .env
uv sync --dev
uv run alembic upgrade head
uv run load-data
uv run uvicorn misrepresentantes.main:app --reload
```

## Datos

`uv run load-data` lee dos archivos versionados en `src/misrepresentantes/ingest/data/`:

- `geography.csv`: las 346 comunas con su provincia, región, distrito y circunscripción senatorial. Se genera con `uv run python -m scripts.build_geography` a partir del archivo territorial de SERVEL.
- `officials.csv`: copia de `scrape_data/raw_information.csv`, producido por `uv run python -m scripts.scrape_officials` (SERVEL, Senado, BCN y Cámara).

La carga reemplaza todo el contenido en una sola transacción y **se niega a guardar** si los datos rompen una regla: un alcalde por comuna, un gobernador por región, y el número legal de escaños por distrito (155 diputados) y por circunscripción (50 senadores). Cada representante queda asociado a la unidad por la que fue electo (comuna, circunscripción provincial, región, distrito o circunscripción senatorial), y la página de una comuna reúne a todos los que la representan.

No se ejecuta en entorno `production`: producción usa la base de datos empaquetada.

Para actualizar los datos: volver a ejecutar el scraper, copiar `scrape_data/raw_information.csv` sobre `officials.csv` y correr `uv run load-data`.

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

El sitio corre en Railway como un **servicio web sin estado** (`railway.json` + `Dockerfile.prod`). La base de datos viaja dentro de la imagen y se abre en modo solo lectura: sin volumen ni migraciones al arrancar, lo que permite réplicas y despliegues sin caída. El build falla si la base no corresponde a los datos y migraciones del código (`uv run verify-data`).

Variables en Railway:

```
ENV=production
APP_SECRET=<secreto-robusto-de-al-menos-32-caracteres>
RATE_LIMIT_PER_MINUTE=30
PORT=8000
```

No definas `DATABASE_URL` en Railway: la imagen trae el valor correcto.

Diseño, decisiones y pasos manuales en el panel: [`docs/diseno-servicio-railway.md`](docs/diseno-servicio-railway.md). Guía de despliegue: [`DEVELOPMENT.md`](DEVELOPMENT.md#despliegue-en-producción-railway).
