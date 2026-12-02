# Guía de desarrollo y despliegue

Este documento describe el flujo de trabajo para desarrollar, probar y desplegar la plataforma **Mis Representantes**. Se redacta en español formal de Chile.

## Requisitos previos

- Python 3.13
- [uv](https://docs.astral.sh/uv/) para la gestión de dependencias y entornos virtuales
- Docker Engine y Docker Compose (opcional, pero recomendado para verificar el despliegue)
- Una cuenta en [Railway](https://railway.app/) para el despliegue en producción

## Configuración inicial del entorno local

1. Clonar el repositorio y posicionarse en su directorio raíz.
2. Copiar el archivo de variables de entorno de ejemplo:

   ```bash
   cp .env.example .env
   ```

   El archivo `.env` contiene valores seguros para desarrollo local. No debe subirse al repositorio.

3. Instalar las dependencias del proyecto, incluidas las de desarrollo:

   ```bash
   uv sync --dev
   ```

   Esto crea un entorno virtual gestionado por `uv` dentro del directorio `.venv/`.

## Generación de la base de datos local

La carga de datos es **local y ejecuta Python directamente**. Produce el archivo `misrepresentantes.db` en la raíz del proyecto, el cual se versiona en Git y se empaqueta en las imágenes Docker.

```bash
# Crear o actualizar las tablas de la base de datos
uv run alembic upgrade head

# Cargar las autoridades reales
uv run load-data
```

`load-data` lee `src/misrepresentantes/ingest/data/geography.csv` y `officials.csv` (ambos versionados) y reemplaza todo el contenido en una sola transacción, por lo que puede ejecutarse cuantas veces se quiera. Si los datos no cumplen las reglas de validación (escaños por distrito y circunscripción, un alcalde por comuna, un gobernador por región, comunas y partidos conocidos), el comando falla sin escribir nada.

### Actualizar los datos

1. Ejecutar el scraper: `uv run python -m scripts.scrape_officials --only all` (requiere el grupo de dependencias `scrape`).
2. Revisar `scrape_data/_scrape_notes.md`.
3. Copiar `scrape_data/raw_information.csv` a `src/misrepresentantes/ingest/data/officials.csv` y actualizar `officials_scraped_on` en `manifest.json`.
4. Ejecutar `uv run load-data` y versionar `misrepresentantes.db` junto con los CSV.

Si el mapa electoral cambia, regenerar `geography.csv` con `uv run python -m scripts.build_geography` (lee `scrape_data/.cache/territorios.zip` y `comunas_chile_cut.csv`).

## Ejecución local sin Docker

Una vez generada la base de datos, iniciar el servidor de desarrollo con recarga automática:

```bash
uv run uvicorn misrepresentantes.main:app --reload
```

La aplicación quedará disponible en http://localhost:8000.

La documentación interactiva de FastAPI está disponible en:

- http://localhost:8000/docs (Swagger UI)
- http://localhost:8000/openapi.json

## Ejecución local con Docker Compose

Docker Compose replica el entorno de producción en la máquina local, incluido un volumen persistente para la base de datos.

```bash
# Asegurarse de haber generado misrepresentantes.db previamente
uv run alembic upgrade head
uv run load-data

# Construir y levantar los servicios
docker compose up --build
```

La aplicación quedará disponible en http://localhost:8000.

### Comportamiento del volumen en Docker Compose

Al iniciar, el script `scripts/entrypoint.sh` compara el hash SHA-256 del archivo `misrepresentantes.db` empaquetado en la imagen con el registrado en `/data/misrepresentantes.db.source-sha256`. Si el volumen `sqlite_data` no tiene base de datos, o la empaquetada cambió, la copia hacia `/data/misrepresentantes.db`. Si se reinicia la misma imagen, reutiliza la existente.

La base de datos solo contiene información publicada (no hay datos ingresados por usuarios), por lo que reemplazarla no pierde información.

## Ejecución de pruebas

El proyecto utiliza `pytest` con cobertura de código. La cobertura mínima exigida es del 80%.

```bash
uv run pytest
```

Para ejecutar únicamente la suite de pruebas sin reporte detallado:

```bash
uv run pytest src/tests -q
```

### Verificación de estilo y formato

El proyecto utiliza `ruff` como linter y formateador.

```bash
# Revisar estilo
uv run ruff check src/ scripts/

# Verificar formato
uv run ruff format --check src/ scripts/

# Aplicar correcciones de formato automáticamente
uv run ruff format src/ scripts/
```

### Comprobación de tipos

Opcionalmente, puede ejecutarse `mypy` para verificar el tipado estático:

```bash
uv run mypy src/misrepresentantes
```

## Migraciones de base de datos

El proyecto utiliza Alembic para gestionar cambios en el esquema.

```bash
# Crear una nueva migración automática a partir de los modelos
uv run alembic revision --autogenerate -m "descripción del cambio"

# Aplicar las migraciones pendientes
uv run alembic upgrade head

# Revertir una migración
uv run alembic downgrade -1
```

Importante: luego de modificar modelos, se debe generar la migración correspondiente, aplicarla localmente y regenerar `misrepresentantes.db` si corresponde.

## Flujo de trabajo de desarrollo típico

1. Modificar el código fuente en `src/misrepresentantes/`.
2. Ejecutar las pruebas: `uv run pytest`.
3. Ejecutar el linter y el formateador: `uv run ruff check src/ scripts/` y `uv run ruff format src/ scripts/`.
4. Si se modificaron modelos, generar y aplicar la migración correspondiente.
5. Regenerar la base de datos si los datos o el esquema cambiaron: `uv run alembic upgrade head && uv run load-data`.
6. Verificar localmente con Docker Compose: `docker compose up --build`.
7. Confirmar los cambios y subirlos al repositorio.

## Despliegue en producción (Railway)

El proyecto está configurado para desplegarse en Railway mediante `Dockerfile.prod` y `railway.json`.

### Base de datos empaquetada en la imagen

El archivo `misrepresentantes.db` debe versionarse en Git. `Dockerfile.prod` lo copia dentro de la imagen Docker, de modo que Railway puede desplegar y servir los datos inmediatamente, sin depender de un volumen externo ni de cargar datos en el contenedor de producción.

### Variables de entorno requeridas en Railway

Configure las siguientes variables de entorno en el panel de Railway:

```text
ENV=production
APP_SECRET=<secreto-robusto-de-al-menos-32-caracteres>
DATABASE_URL=sqlite:////data/misrepresentantes.db
RATE_LIMIT_PER_MINUTE=30
PORT=8000
```

`ENV=production` produce los siguientes efectos:

- Se ocultan los endpoints `/docs` y `/openapi.json`.
- Se activa `TrustedHostMiddleware`, permitiendo los hosts `misrepresentantes.cl`, `*.misrepresentantes.cl`, `*.railway.app`, `*.up.railway.app` y `healthcheck.railway.app`.
- Se exige que `APP_SECRET` tenga al menos 32 caracteres.

`PORT=8000` es obligatorio. Railway utiliza esta variable para dirigir el tráfico entrante y para el healthcheck. La aplicación expone internamente el puerto 8000; si `PORT` tiene otro valor o no está configurada, el healthcheck falla con "service unavailable" aunque el contenedor haya iniciado correctamente.

### Volumen persistente en Railway

Puede montarse un volumen persistente de Railway en `/data`. El script `scripts/entrypoint.sh` gestiona la inicialización:

- Si el volumen no tiene base de datos, o el hash de la base empaquetada (`/srv/misrepresentantes.db`) difiere del registrado en `/data/misrepresentantes.db.source-sha256`, la copia hacia el volumen. Así, cada despliegue con datos nuevos los publica.
- Si el hash coincide, reutiliza la base de datos existente.
- Finalmente, ejecuta `alembic upgrade head` e inicia el servidor.

Cualquier cambio manual en la base de datos del volumen se pierde en el siguiente despliegue con datos nuevos.

### Pasos para desplegar

1. Asegurarse de que `misrepresentantes.db` esté actualizado y versionado en Git:

   ```bash
   uv run alembic upgrade head
   uv run load-data
   git add misrepresentantes.db src/misrepresentantes/ingest/data/
   git commit -m "Actualiza datos"
   git push origin main
   ```

2. Conectar el repositorio con Railway.
3. Configurar las variables de entorno indicadas anteriormente.
4. Iniciar el despliegue. Railway utilizará `Dockerfile.prod` según lo indicado en `railway.json`.

### Verificación del despliegue

Railway realiza un healthcheck sobre `/health`. Tras el despliegue, puede verificarse accediendo a:

```text
https://<dominio-asignado-por-railway>/health
```

La respuesta esperada es:

```json
{"status":"ok"}
```

## Consideraciones de seguridad

- El archivo `.env` nunca debe versionarse. Está protegido por `.gitignore`.
- El comando `uv run load-data` está bloqueado con `ENV=production`.
- En producción, el contenedor ejecuta el servidor con un usuario no privilegiado (`app`).

## Resumen de comandos frecuentes

| Acción | Comando |
|--------|---------|
| Instalar dependencias | `uv sync --dev` |
| Generar base de datos local | `uv run alembic upgrade head && uv run load-data` |
| Ejecutar localmente | `uv run uvicorn misrepresentantes.main:app --reload` |
| Ejecutar con Docker | `docker compose up --build` |
| Ejecutar pruebas | `uv run pytest` |
| Verificar estilo | `uv run ruff check src/ scripts/` |
| Verificar formato | `uv run ruff format --check src/ scripts/` |
| Crear migración | `uv run alembic revision --autogenerate -m "mensaje"` |
| Aplicar migraciones | `uv run alembic upgrade head` |
