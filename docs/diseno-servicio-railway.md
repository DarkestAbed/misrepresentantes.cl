# Diseño del servicio en Railway

Estado: implementado (2026-12-02). Desde la misma fecha el servicio vive en un proyecto propio de Railway (`misrepresentantes`, servicio `web`), descrito en `.railway/railway.ts` y desplegado con `railway up` desde la CLI, sin integración con GitHub. Ver [DEVELOPMENT.md](../DEVELOPMENT.md#despliegue-en-producción-railway).

## Contexto

Desde que el sitio usa datos reales, la base de datos es **contenido publicado de solo lectura**: se construye localmente con `uv run load-data`, se versiona en Git (`misrepresentantes.db`) y viaja dentro de la imagen. Ningún usuario escribe en ella.

El despliegue anterior seguía tratándola como estado mutable:

| Problema | Consecuencia |
|---|---|
| El contenedor copiaba la base a un volumen en `/data` y servía desde ahí | En Railway, un servicio con volumen **no puede tener réplicas** y **siempre tiene una breve caída en cada despliegue** (Railway no monta el volumen en dos despliegues a la vez). |
| Migraciones de Alembic en cada arranque | Arranque más lento y una base de datos que puede divergir de la que se probó. |
| `uv run` en tiempo de ejecución y `uv:latest` sin fijar | Imagen no reproducible; `uv` resuelve el entorno en cada arranque. |
| El límite de solicitudes confiaba en el primer valor de `X-Forwarded-For` | Cualquier cliente podía enviar una IP falsa y evitar el límite. El diccionario de IPs además crecía sin límite. |
| El healthcheck solo comprobaba `SELECT 1` | Un despliegue con la base vacía o desactualizada pasaba como sano. |
| Cada commit (incluso solo documentación) redesplegaba | Despliegues innecesarios. |

## Diseño

Un único servicio web **sin estado**. La base de datos es un artefacto inmutable de la imagen, abierto en modo solo lectura.

```
                    ┌──────────────────────────── Railway (proyecto) ────────────────────────────┐
 navegador ──HTTPS──▶  Edge de Railway  ──▶  servicio "web" (Dockerfile.prod)                      │
                    │   (TLS, dominio)        ├─ réplica 1: uvicorn ─▶ /srv/misrepresentantes.db (ro) │
                    │                         └─ réplica N: uvicorn ─▶ /srv/misrepresentantes.db (ro) │
                    │                         sin volumen · healthcheck /health · despliegue con solape │
                    └────────────────────────────────────────────────────────────────────────────┘

 GitHub main ──(watchPatterns)──▶ build Docker ──▶ verificación de datos en build ──▶ deploy con solape
```

### Decisiones

1. **Base de datos dentro de la imagen, solo lectura.** `DATABASE_URL` por defecto en la imagen apunta a `/srv/misrepresentantes.db` con `mode=ro&immutable=1`. SQLite no toma bloqueos y cualquier escritura falla. Sin volumen, el servicio puede escalar a varias réplicas y desplegarse sin caída.
2. **La imagen no se construye si la base está desactualizada.** El build ejecuta `verify-data`, que exige que la base esté en la última migración de Alembic y que su versión de datos (hash de `geography.csv`, `officials.csv` y del código del cargador: `loader.py` y `reference.py`) coincida con la del código empaquetado. Lo mismo se comprueba en CI. Olvidar `uv run load-data` ya no llega a producción.
3. **El healthcheck valida los datos.** `/health` responde 503 si la base no tiene una versión de datos o si no coincide con la de la imagen. Railway solo enruta tráfico al nuevo despliegue cuando responde 200; si falla, el anterior sigue atendiendo.
4. **Despliegue con solape.** `overlapSeconds` mantiene el despliegue anterior activo mientras el nuevo arranca, y `drainingSeconds` deja terminar las solicitudes en curso antes de `SIGKILL`. Uvicorn cierra limpiamente al recibir `SIGTERM`.
5. **Imagen multi-etapa y fijada.** `uv` fijado a una versión, `uv sync --locked`, paquete instalado sin modo editable, bytecode precompilado. La imagen final no contiene `uv`, Alembic, los fuentes ni la caché: solo el entorno virtual y la base. Arranca `uvicorn` directamente, como usuario no root, con la base propiedad de root (no escribible).
6. **IP del cliente detrás del proxy.** Variable `CLIENT_IP_HEADER` (vacía por defecto: IP del socket). En Railway vale `X-Real-IP`, que el edge sobrescribe en cada solicitud. Se comprobó en producción que Railway **reenvía `X-Forwarded-For` tal como lo envía el cliente** (no le agrega la IP real), por lo que no sirve para identificar clientes. El registro de IPs elimina entradas vencidas.
7. **Despliegue explícito.** El código se sube con `railway up` (sin despliegue automático desde GitHub), y la configuración del servicio está en `.railway/railway.ts` (Infraestructura como Código; `railway.json` queda obsoleto desde 2027-01-01).
8. **Una réplica por defecto.** Con el servicio sin estado basta cambiar `numReplicas` en `railway.json` para escalar. Más réplicas implican más costo y el límite de solicitudes (en memoria) pasa a ser por réplica: el límite efectivo es `RATE_LIMIT_PER_MINUTE × réplicas`.

### Fuera de alcance (por ahora)

- **Postgres u otro servicio de base de datos:** innecesario para contenido de solo lectura de ~2 MB.
- **Límite de solicitudes compartido (Redis):** solo se justifica con varias réplicas y abuso real; el WAF de Railway es la alternativa sin código.
- **Región:** Railway no tiene región en Sudamérica; la más cercana a Chile es *US East* (`us-east4-eqdc4a`, Virginia). Se elige en el panel del servicio (no se fija en `railway.json` para no mover el servicio sin querer).
- **Entorno de staging / entornos por PR:** Railway los soporta (y `railway.json` admite ajustes por entorno). Recomendado cuando haya más de una persona desplegando.

## Flujo de publicación de datos

1. `uv run python -m scripts.scrape_officials --only all`
2. Copiar `scrape_data/raw_information.csv` a `src/misrepresentantes/ingest/data/officials.csv`; actualizar `manifest.json`.
3. `uv run alembic upgrade head && uv run load-data && uv run verify-data`
4. Commit (CSV + `misrepresentantes.db`), PR, CI verde, merge a `main` → Railway construye, verifica y despliega con solape.

## Pasos manuales en Railway (una vez)

En el panel del servicio:

1. **Variables:** eliminar `DATABASE_URL` (la imagen trae el valor correcto). Si se deja con `/data/...`, el healthcheck fallará en cuanto los datos cambien y el despliegue no avanzará; los logs lo indican. Mantener `ENV=production`, `APP_SECRET`, `RATE_LIMIT_PER_MINUTE`, `PORT=8000`.
2. **Volumen:** en *Settings*, ver si hay un volumen montado en `/data`. Si existe, desmontarlo y eliminarlo **después** de que el primer despliegue con este diseño esté sano. Mientras siga montado, Railway mantiene la caída breve en cada despliegue e impide réplicas.
3. **Región (opcional):** *Settings → Region → US East*.
4. Verificar en los logs que `/health` responde `{"status":"ok","data_version":"…"}` y que el límite de solicitudes ve la IP real (ver abajo).

**Comprobar el límite de solicitudes:** tras el despliegue, repetir más de `RATE_LIMIT_PER_MINUTE` veces en un minuto `curl -H 'X-Real-IP: 1.2.3.4' -H 'X-Forwarded-For: 5.6.7.8' https://<dominio>/api/comunas?q=a` cambiando los valores falsos en cada solicitud: debe terminar respondiendo 429.

## Reversión

- **Datos o código:** revertir el commit en `main`; Railway redespliega la imagen anterior (con su propia base).
- **Inmediata:** *Deployments → Redeploy* sobre un despliegue anterior en el panel.

## Desarrollo local

`docker compose` sigue usando `Dockerfile` (recarga en caliente) y `scripts/entrypoint.sh`, que copia la base a un volumen local. No afecta producción.
