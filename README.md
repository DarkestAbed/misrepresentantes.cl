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
├── scripts/                   # Scripts de utilidad (entrypoint Docker)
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

### Preparar la base de datos de ejemplo

El proceso de seeding es **local y ejecuta Python directamente**. Genera (o actualiza) el archivo `misrepresentantes.db` en la raíz del proyecto con datos sintéticos.

```bash
cp .env.example .env

# Crear/actualizar tablas y poblar la base de datos local
uv run alembic upgrade head
uv run seed
```

El archivo `misrepresentantes.db` resultante puede versionarse en Git y será empaquetado en las imágenes Docker.

### Con Docker Compose

```bash
# Asegúrate de haber generado misrepresentantes.db primero (ver arriba)
docker compose up --build
```

La aplicación estará disponible en http://localhost:8000.

La primera vez que se levanta el contenedor, el script `scripts/entrypoint.sh` copia la base de datos empaquetada en la imagen a `/data/misrepresentantes.db` **solo si aún no existe una** en el volumen `sqlite_data`. Si reinicias el contenedor, se reutiliza la base de datos existente en el volumen.

Para forzar una regeneración completa con nuevos datos de ejemplo:

```bash
uv run alembic upgrade head
uv run seed
docker compose down -v   # elimina el volumen con la base de datos anterior
docker compose up --build
```

### Sin Docker

```bash
cp .env.example .env
uv sync --dev
uv run alembic upgrade head
uv run seed
uv run uvicorn misrepresentantes.main:app --reload
```

## Datos sintéticos

Para llenar la base de datos con datos de ejemplo en desarrollo:

```bash
uv run alembic upgrade head
uv run seed
```

Solo funciona en entorno `local`. Genera 6 representantes por cada una de las 50 comunas (300 en total), más regiones, provincias, comunas, cargos y partidos.

El generador es **determinista** (`random.Random(42)`) y **idempotente**: si la versión de seed ya fue aplicada, se salta la ejecución.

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

El proyecto está configurado para desplegarse en Railway usando `Dockerfile.prod`.

### Base de datos empaquetada en la imagen

El archivo `misrepresentantes.db` puede (y debe) versionarse en Git. `Dockerfile.prod` lo copia dentro de la imagen, por lo que Railway puede desplegar y mostrar los datos de ejemplo inmediatamente sin depender de un volumen externo.

### Variables de entorno en producción

Configura al menos estas variables en Railway:

```
ENV=production
APP_SECRET=<secreto-robusto-de-al-menos-32-caracteres>
DATABASE_URL=sqlite:////data/misrepresentantes.db
RATE_LIMIT_PER_MINUTE=30
PORT=8000
```

`ENV=production` oculta `/docs` y `/openapi.json`, activa `TrustedHostMiddleware`, y fuerza un `APP_SECRET` de al menos 32 caracteres.

`PORT=8000` es obligatorio: Railway utiliza esta variable para determinar el puerto al que dirige el tráfico y al que apunta el healthcheck. El `entrypoint.sh` arranca uvicorn en `--port "${PORT:-8000}"`, así que el valor debe coincidir con el puerto expuesto en la imagen; sin esta variable, el healthcheck falla con "service unavailable".

### Volumen persistente en Railway (opcional)

Si deseas que la base de datos persista entre reinicios de contenedor (por ejemplo, para datos reales ingresados manualmente), monta un volumen persistente de Railway en `/data`.

El `entrypoint.sh` se encarga de la inicialización:

- Si `/data/misrepresentantes.db` ya existe en el volumen, lo utiliza.
- Si no existe, copia la base de datos empaquetada desde la imagen (`/srv/misrepresentantes.db`) al volumen.
- Luego ejecuta `alembic upgrade head` y arranca el servidor.
