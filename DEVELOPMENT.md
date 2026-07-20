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

El proceso de generación de datos sintéticos es **local y ejecuta Python directamente**. Produce el archivo `misrepresentantes.db` en la raíz del proyecto, el cual será empaquetado en las imágenes Docker y puede versionarse en Git.

```bash
# Crear o actualizar las tablas de la base de datos
uv run alembic upgrade head

# Generar los datos de ejemplo
uv run seed
```

El generador es determinista (`random.Random(42)`) e idempotente: si la versión actual del seed ya fue aplicada, el comando no realiza cambios.

Para forzar una regeneración completa, puede eliminarse el archivo `misrepresentantes.db` y volver a ejecutar los comandos anteriores.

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
uv run seed

# Construir y levantar los servicios
docker compose up --build
```

La aplicación quedará disponible en http://localhost:8000.

### Comportamiento del volumen en Docker Compose

La primera vez que se levanta el contenedor, el script `scripts/entrypoint.sh` detecta que el volumen `sqlite_data` no contiene una base de datos y copia el archivo `misrepresentantes.db` empaquetado en la imagen hacia `/data/misrepresentantes.db`.

Si se reinicia el contenedor, el script detecta la base de datos existente en el volumen y la reutiliza. Esto evita sobrescribir datos persistentes accidentalmente.

Para regenerar la base de datos desde cero:

```bash
uv run alembic upgrade head
uv run seed
docker compose down -v   # elimina el volumen persistente
docker compose up --build
```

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
5. Regenerar la base de datos de ejemplo si los datos o el esquema cambiaron: `uv run seed`.
6. Verificar localmente con Docker Compose: `docker compose up --build`.
7. Confirmar los cambios y subirlos al repositorio.

## Despliegue en producción (Railway)

El proyecto está configurado para desplegarse en Railway mediante `Dockerfile.prod` y `railway.json`.

### Base de datos empaquetada en la imagen

El archivo `misrepresentantes.db` debe versionarse en Git. `Dockerfile.prod` lo copia dentro de la imagen Docker, de modo que Railway puede desplegar y servir los datos de ejemplo inmediatamente, sin depender de un volumen externo ni de ejecutar seeding en el contenedor de producción.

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

Si desea que la base de datos persista entre reinicios del contenedor, por ejemplo para conservar datos reales ingresados manualmente, configure un volumen persistente de Railway montado en `/data`.

El script `scripts/entrypoint.sh` gestiona la inicialización de forma segura:

- Si `/data/misrepresentantes.db` existe en el volumen, lo utiliza.
- Si no existe, copia la base de datos empaquetada desde la imagen (`/srv/misrepresentantes.db`) hacia el volumen.
- Finalmente, ejecuta `alembic upgrade head` e inicia el servidor.

### Pasos para desplegar

1. Asegurarse de que `misrepresentantes.db` esté actualizado y versionado en Git:

   ```bash
   uv run alembic upgrade head
   uv run seed
   git add misrepresentantes.db
   git commit -m "Actualiza base de datos de ejemplo"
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
- El comando `uv run seed` solo funciona con `ENV=local`. Está bloqueado en producción.
- El parámetro `force=True` del seed está deshabilitado para evitar borrados accidentales.
- En producción, el contenedor ejecuta el servidor con un usuario no privilegiado (`app`).

## Resumen de comandos frecuentes

| Acción | Comando |
|--------|---------|
| Instalar dependencias | `uv sync --dev` |
| Generar base de datos local | `uv run alembic upgrade head && uv run seed` |
| Ejecutar localmente | `uv run uvicorn misrepresentantes.main:app --reload` |
| Ejecutar con Docker | `docker compose up --build` |
| Ejecutar pruebas | `uv run pytest` |
| Verificar estilo | `uv run ruff check src/ scripts/` |
| Verificar formato | `uv run ruff format --check src/ scripts/` |
| Crear migración | `uv run alembic revision --autogenerate -m "mensaje"` |
| Aplicar migraciones | `uv run alembic upgrade head` |
