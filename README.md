# Proyecto integrador — Gym App con datos de salud 🏋️‍♀️

Aplicación web llevada por todo el ciclo de desarrollo seguro (Aplicaciones Seguras, UTP): diseño con
STRIDE, análisis OWASP, desarrollo seguro, SAST, pipeline CI/CD, despliegue en Render y monitoreo.

App gamificada para entrenar: un **admin** (entrenador) carga programas y una **atleta** registra sus
series, gana XP, sube de nivel, mantiene rachas y desbloquea logros. El módulo de **salud** guarda peso,
IMC, sueño, agua, frecuencia cardiaca en reposo, energía, dolor y un perfil con lesiones, alergias y
condiciones médicas: los datos que más merecen protección. **Solo datos ficticios.**

- **Backend:** FastAPI + SQLModel + SQLite. Argon2id, JWT en cookie HttpOnly, cifrado en reposo de los datos de salud.
- **Frontend:** PWA con Vite + React + TypeScript + TanStack Query.
- **Despliegue:** imagen única (API + PWA) publicada en GHCR y desplegada en Render por el pipeline.

## Entregables

| Check | Documento |
|---|---|
| 1 — Modelo de amenazas | [docs/01-modelo-de-amenazas.md](docs/01-modelo-de-amenazas.md) |
| 2 — Análisis de vulnerabilidades | [docs/02-analisis-de-vulnerabilidades.md](docs/02-analisis-de-vulnerabilidades.md) |
| 3 — Desarrollo seguro | [docs/03-controles.md](docs/03-controles.md) · [USO_DE_IA.md](USO_DE_IA.md) |
| 4 — SAST | [docs/04-sast.md](docs/04-sast.md) |
| 5 — Pipeline CI/CD | [.github/workflows/ci.yml](.github/workflows/ci.yml) · [docs/05-pipeline.md](docs/05-pipeline.md) |
| 6 — Nube | [docs/06-nube.md](docs/06-nube.md) |
| 7 — Monitoreo e incidente | [.github/workflows/monitoreo.yml](.github/workflows/monitoreo.yml) · [docs/07-incidente.md](docs/07-incidente.md) |
| 8 — Informe final | [docs/INFORME.md](docs/INFORME.md) |

Capturas en [docs/evidencias/](docs/evidencias/).

---

## Desarrollo local (Windows + PowerShell)

Requisitos: Python 3.12 (vía uv), uv, Node.js 24. Docker solo para probar la imagen.

### 1. Backend

```powershell
cd backend
uv python install 3.12      # solo la primera vez
uv venv                     # crea backend\.venv con la versión de .python-version
uv sync                     # instala dependencias

# Configuración de desarrollo (cookie sin Secure porque es http)
Copy-Item ..\.env.example .env
notepad .env                # pon COOKIE_SECURE=false y una SECRET_KEY cualquiera

# Crear usuarios (te pide la contraseña, mínimo 8 caracteres)
uv run python -m app.cli crear-usuario --nombre admin --rol admin
uv run python -m app.cli crear-usuario --nombre ana --rol atleta

# Arrancar la API en http://localhost:8000 (docs en http://localhost:8000/api/docs)
uv run uvicorn app.main:app --reload
```

La base de datos se guarda en `backend\data\gym.db`.

Tests y lint:

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

### 2. Frontend

En otra terminal:

```powershell
cd frontend
npm install
npm run dev                 # http://localhost:5173
```

Vite hace de proxy de `/api` hacia `http://localhost:8000`, así que no hay problemas de CORS ni de cookies.
Para probarlo desde el móvil en la misma red: `npm run dev -- --host` y abre la IP del PC.

Comprobaciones:

```powershell
npm run lint
npm run typecheck
npm run build
```

### Probar la imagen de producción (Docker Desktop)

```powershell
docker build -t proy-integracion .
docker run --rm -p 8000:8000 -e COOKIE_SECURE=false -e SECRET_KEY=una-clave-local-de-al-menos-32-caracteres proy-integracion
# http://localhost:8000 (PWA y API en el mismo origen)
```

### Uso

1. Entra como **admin** → *Programas* → *+ Nuevo*. Crea los días de la semana 1 con sus ejercicios
   y su playlist; usa *Copiar S1 a todas* si las semanas se repiten.
   Si prefieres preparar el programa en Excel, mira [Importar desde Excel o CSV](#importar-desde-excel-o-csv).
2. Pestaña *Atleta* → elige el programa y la fecha de inicio → *Asignar programa*.
3. Entra como **atleta**: en *Hoy* verás el día que toca. *¡Empezar entrenamiento!*, anota peso,
   reps y RIR (se guarda solo) y pulsa *Terminar sesión* para ver tu XP y logros.

### Entrenamiento libre (sin programa)

Sin programa asignado (o con *Entrenamiento libre →* en el día del programa), *Hoy* muestra
**¿Qué entrenas hoy?**: elige grupos (pierna, glúteo, espalda, pecho, hombro, brazos, core) y
*¡Vamos!*. Luego *+ Agregar ejercicio* abre el catálogo (~60 ejercicios precargados, con buscador);
si falta uno, escríbelo, elige su grupo y *Crear*.

- Por serie se anota **peso, reps y RPE** (1–10, admite medios: 7.5). Se guarda solo y también en
  el teléfono si se pierde la conexión.
- Si ese ejercicio ya se hizo antes (en libre o en un programa, se compara por nombre), aparece
  **La última vez** con cada serie (`42.5 kg × 8 @8`) y los campos vacíos sugieren esos valores.
- El entrenamiento empezado se retoma al volver a *Hoy*; *Descartar entrenamiento* lo borra.
- **Canción del día:** una canción o playlist de Karol G, Feid, Rauw Alejandro, Bad Bunny o
  Taylor Swift (rota cada día; enlace de búsqueda en Spotify). Lista en `backend/app/services/musica.py`.
- El catálogo se siembra al arrancar desde `backend/app/services/catalogo.py`; añadir nombres ahí
  los agrega en el siguiente arranque. El editor de programas sugiere estos nombres para que la
  "última vez" funcione también entre programa y libre.

### Importar desde Excel o CSV

En *Programas* → *📥 Importar desde Excel o CSV*:

1. Descarga la **plantilla** (Excel o CSV). Trae un ejemplo y una hoja de instrucciones.
2. Llénala con **una fila por ejercicio**:

   | semana | dia | nombre_dia | playlist | notas_dia | ejercicio | series | reps_min | reps_max | rir | descanso_seg | notas |
   |---|---|---|---|---|---|---|---|---|---|---|---|
   | 1 | 1 | Pierna y glúteo | https://open.spotify.com/... | Calienta 10 min | Sentadilla | 4 | 8 | 10 | 2 | 120 | |
   | | | | | | Hip thrust | 4 | 10 | 12 | 2 | 1:30 | Pausa arriba |

   - Si `semana` o `dia` quedan vacíos se usa el valor de la fila de arriba.
   - `nombre_dia`, `playlist` y `notas_dia` solo hacen falta en la primera fila de cada día.
   - `rir`, `descanso_seg` (segundos o `1:30`) y `notas` son opcionales.
   - Los encabezados no distinguen mayúsculas ni tildes (`Día`, `Reps máx`… funcionan).
     También se acepta una sola columna `reps` con `10` u `8-12`.
3. Sube el archivo. Si solo llenaste la semana 1, indica el total de semanas y deja marcado
   *Repetir las semanas del archivo* para copiarla a todas.
4. El programa se abre en el editor **sin guardar**: revísalo y pulsa *Guardar programa*.
   Si hay errores, se muestran por número de fila.

Acepta `.xlsx` y `.csv` (separado por `;`, `,` o tabulador; UTF-8 o el formato de Excel en español).
Los `.xls` antiguos no: ábrelos en Excel y guárdalos como `.xlsx`.

Hay un archivo de ejemplo (datos ficticios) en [`ejemplos/programa-1-semana.csv`](ejemplos/programa-1-semana.csv).

---

## Despliegue

Lo hace el pipeline: ver [docs/05-pipeline.md](docs/05-pipeline.md) y [docs/06-nube.md](docs/06-nube.md).

## API

Todo bajo `/api`. Documentación interactiva en `/api/docs` **solo en desarrollo** (`COOKIE_SECURE=false`).

| Método | Ruta | Quién |
|---|---|---|
| POST | `/auth/login`, `/auth/logout` · GET `/auth/me` | todos |
| GET, POST | `/programas` · GET, PUT, DELETE `/programas/{id}` | admin |
| POST, GET | `/asignaciones` · GET `/usuarios` | admin |
| GET | `/programas/plantilla?formato=xlsx\|csv` · POST `/programas/importar` | admin |
| GET | `/hoy` (`?dia_id=` para elegir otro día de la semana) | atleta |
| POST | `/sesiones` · PUT `/sesiones/{id}/series` · POST `/sesiones/{id}/finalizar` | atleta |
| POST | `/sesiones/libre` (crea o retoma) · DELETE `/sesiones/{id}` (descartar sin terminar) | atleta |
| GET, POST | `/catalogo` (ejercicios por grupo; POST agrega uno propio) · GET `/musica/hoy` | todos |
| GET | `/ejercicios/ultima-vez?nombres=..&nombres=..` | atleta / admin |
| GET | `/sesiones?desde=&hasta=` | atleta / admin (`?usuario_id=`) |
| GET | `/progreso`, `/logros`, `/ejercicios`, `/ejercicios/{nombre}/historial` | atleta / admin |
| GET, POST | `/metas` · PATCH `/metas/{id}` | atleta / admin |
| GET, PUT | `/salud/perfil` (PUT solo el propio) | atleta / admin lee (`?usuario_id=`, auditado) |
| GET, POST | `/salud/registros` · DELETE `/salud/registros/{id}` (solo el propio) | atleta / admin lee |
| GET | `/salud/resumen` (IMC, tendencia de peso, promedios de 7 días) | atleta / admin lee |
| GET | `/health` (monitoreo) | público |

## Gamificación

- **XP por sesión:** 50 base, +5 por serie registrada, +20 si completó todas las series prescritas
  (en libre: al menos 3 ejercicios con 3 series cada uno), +10 si registró peso en todas.
- **Niveles:** tabla `NIVELES` en `backend/app/services/xp.py`.
- **Racha semanal:** una semana cuenta si se completan al menos las sesiones programadas
  (las sesiones libres también cuentan). Sin programa, la semana va de lunes a domingo y se
  cumple con 3 sesiones (`SESIONES_SEMANA_LIBRE` en `services/rachas.py`).
- **Logros:** primera sesión, 5 y 10 sesiones, semana perfecta, racha de 3 y 8 semanas,
  primer PR, 1000 y 5000 XP.
- **Metas:** sesiones totales o peso máximo en un ejercicio, calculadas desde los registros.
