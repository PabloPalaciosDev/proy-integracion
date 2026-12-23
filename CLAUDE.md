# CLAUDE.md — convenciones de gym-app

App web gamificada para dos personas: un **admin** (carga programas) y una **atleta** (entrena).
Muy ligera: FastAPI + SQLite en el backend, PWA React en el frontend, una sola imagen desplegada en Render.
Es el **proyecto integrador** de Aplicaciones Seguras: todo cambio pasa por el pipeline y debe mantener los controles.
**Solo datos ficticios.**

## Entorno de desarrollo

- **Windows 11 + PowerShell.** Los comandos de README y docs deben funcionar en PowerShell.
  No usar `export`, `source`, `rm -rf`, etc. en documentación de desarrollo local.
- Docker solo para probar la imagen (`Dockerfile` de la raíz). El día a día corre sin Docker.
- `.gitattributes` fuerza `eol=lf` (scripts y Dockerfiles se ejecutan en Linux).

### Versiones

| Herramienta | Versión |
|---|---|
| Python | **3.12** (fijado en `backend/.python-version`) |
| uv | 0.13.x |
| Node.js / npm | 24.x / 12.x (`engines.node >= 24`) |

**Por qué Python 3.12 y no 3.15:** se intentó primero con 3.15, pero `uvicorn[standard]`
depende de PyYAML, que no publica wheels para 3.15 y requiere compilar con Microsoft C++
Build Tools. Se cambió a 3.12 (`uv python install 3.12`). `pyproject.toml` mantiene
`requires-python = ">=3.12"`. La imagen usa `python:3.12-slim` (misma versión menor).
Si se cambia `.python-version`, cambiar también el `Dockerfile` de la raíz.

## Comandos

Backend (desde `backend/`):

```powershell
uv sync                                   # instala dependencias (crea .venv)
uv run uvicorn app.main:app --reload      # API en http://localhost:8000 (docs: /api/docs)
uv run pytest                             # tests
uv run ruff check .                       # lint
uv run ruff format .                      # formato
uv run python -m app.cli crear-usuario --nombre ana --rol atleta   # la contraseña se pide oculta (no hay --password)
uv run python -m app.cli cambiar-password --nombre ana            # también revoca sus sesiones
```

Frontend (desde `frontend/`):

```powershell
npm install
npm run dev         # http://localhost:5173, proxy de /api -> localhost:8000
npm run lint
npm run typecheck
npm run build
```

Antes de dar algo por terminado: `uv run pytest`, `uv run ruff check .`, `npm run lint`,
`npm run typecheck` y `npm run build` deben pasar.

## Estructura

```
backend/app/
  main.py          app FastAPI, CORS, routers bajo /api, CSRF por Origin, cabeceras, /health, error 500 genérico,
                   docs solo con ENTORNO=desarrollo
  config.py        Settings (pydantic-settings) + validar_produccion() (fail secure) + hoy() con zona horaria
  arranque.py      usuarios iniciales desde ADMIN_*/ATLETA_* (Render gratuito no tiene Shell); nunca sobrescribe
  db.py            engine SQLite, create_all + seed de logros al arrancar
  auth.py          argon2 (pwdlib), JWT en cookie con versión de sesión (logout real), permisos, rate limiter
                   (por IP y por cuenta, con tope de claves)
  models.py        tablas SQLModel
  schemas.py       DTOs de entrada/salida
  cli.py           crear usuarios / cambiar contraseña (no hay registro público)
  migraciones.py   ajustes de esquema SQLite al arrancar (con copia previa de la BD)
  routers/         auth, programas (+asignaciones, usuarios), sesiones (+hoy, libre), progreso (+metas, logros,
                   ejercicios, última vez), catalogo (+música del día)
  estaticos.py     sirve la PWA compilada si STATIC_DIR existe (imagen única de Render)
  cifrado.py       Fernet para campos de salud en reposo (DATOS_CLAVE o derivada de SECRET_KEY)
  seguridad.py     eventos de seguridad en JSON por stdout (sin datos sensibles)
  routers/salud.py perfil, registros diarios y resumen de salud (el admin solo lee, y queda auditado)
  services/        xp, rachas, logros, metas (lógica pura y testeada) + entrenamiento (orquestación)
                   + catalogo (ejercicios por grupo, sembrado) + musica (canción del día, determinista)
                   + importador (Excel/CSV -> ProgramaIn, sin guardar; plantillas descargables)
backend/tests/     test_servicios (unitarios), test_auth, test_permisos, test_flujo (integración),
                   test_libre (entrenamiento libre, catálogo, última vez, música), test_migraciones,
                   test_salud (salud, cifrado, CSRF, auditoría, fuerza bruta), test_estaticos, test_importador,
                   test_controles (logout real, fail secure, usuarios iniciales, CLI, bomba ZIP, límite por cuenta,
                   error 500, sesiones ajenas)
frontend/src/
  api/             client.ts (fetch tipado) y types.ts (espejo de schemas.py)
  pages/           Hoy, Semana, Historial, Salud, Perfil, Login, Admin, AdminPrograma, AdminAtleta
  components/      Entrenamiento (programa), EntrenamientoLibre (+selector de catálogo), InicioLibre,
                   UltimaVez, CancionDelDia, PanelFinalizar, Celebracion, GraficaPeso, ProgramaEditor, ...
  hooks/           useAuth, useOnline
```

## Convenciones

- **Idioma:** dominio, nombres de variables, mensajes de error y UI en español.
  Términos técnicos en inglés solo cuando son estándar (`router`, `schema`, `token`).
- **Backend**
  - Reglas de gamificación en `services/` como funciones puras con tests unitarios.
    Las constantes (XP, tabla `NIVELES`, `MENSAJES_MOTIVACIONALES`, `CATALOGO` de logros) se editan ahí.
  - Sin `Relationship` de SQLModel: consultas explícitas. Al borrar en cascada, hacer `flush()` entre
    hijos y padres (SQLite tiene `foreign_keys=ON`).
  - Permisos: `AdminDep` para escribir programas/asignaciones; `resolver_usuario_objetivo` para que el
    admin consulte datos de la atleta con `?usuario_id=`.
  - Ruff con `line-length = 120`.
  - Esquema: `create_all` al arrancar y después `migraciones.migrar()`: añade columnas que falten y
    reconstruye una tabla si una columna pasó de NOT NULL a opcional (copia la BD a `*.bak-<fecha>` antes).
    Cubre cambios aditivos; para renombrar/borrar columnas, escribir el paso a mano o introducir Alembic.
    Probar con `tests/test_migraciones.py` (usa el DDL de la versión anterior).
  - Importador: `POST /programas/importar` devuelve la vista previa; el frontend la abre en
    `ProgramaEditor` (vía `location.state`) y se guarda con el `POST /programas` normal.
    Errores por fila en `detail.errores` (422). Columnas y alias en `services/importador.py`.
- **Frontend**
  - Sin librerías de UI; CSS propio en `src/styles.css` con variables. **Tema rosa** (es para ella):
    `--rosa` acento, `--rosa-fuerte` fondo de botones con texto blanco (≥ 4.5:1), `--rosa-claro`
    sobretítulos, `--exito` (menta) para hecho/logros, `--aviso`, `--peligro`. `--grad` lleva texto
    blanco encima; `--grad-brillo` solo es decorativo (barras, números grandes).
    Si cambias colores, comprueba el contraste del texto.
  - Móvil primero (390 px de referencia). Inputs con `font-size: 16px` para evitar zoom en iOS.
  - Datos remotos solo con TanStack Query; claves `['hoy', diaId]`, `['progreso', usuarioId]`, etc.
  - Al cambiar un schema del backend, actualizar `src/api/types.ts`.

## Seguridad y pipeline (proyecto integrador)

- `.github/workflows/ci.yml` (CI + Trivy + SBOM + publicar en GHCR con entorno `production` + desplegar) y
  `monitoreo.yml`. Acciones fijadas por SHA: no cambiar a etiquetas. Nunca `continue-on-error` ni `--exit-code 0`.
- `Dockerfile` en la raíz = imagen única: compila la PWA y FastAPI la sirve desde `STATIC_DIR` (mismo origen que `/api`).
- Los textos de salud se guardan cifrados; no los registres en logs (`seguridad._PROHIBIDOS`).
- Con `COOKIE_SECURE=true` no se publican `/api/docs` ni `/api/openapi.json`.
- Documentos de entrega en `docs/` y `USO_DE_IA.md`. `docs/03-controles.md` enlaza líneas exactas: si cambias ese código,
  regenera la tabla y vuelve a fijar los enlaces (`GUIA_CONFIGURACION_Y_DESPLIEGUE.md`, sección 6).
- Documentos: los de cada check en `docs/` (`01`–`07`, `INFORME.md`, capturas en `docs/evidencias/`, DFD en `docs/img/`);
  en la raíz: `GUIA_CONFIGURACION_Y_DESPLIEGUE.md`, `SEGURIDAD.md`, `GUION_1_*`, `GUION_2_*` y `USO_DE_IA.md`.
  Si cambias un control, actualiza también `SEGURIDAD.md` y el total de pruebas citado en los documentos.

## Reglas de negocio clave

- Semana N del programa = días `[fecha_inicio + 7(N-1), fecha_inicio + 7N - 1]`.
- Semana cumplida: sesiones completadas en ese rango ≥ días programados de esa semana.
- Racha: +1 si la semana cumplida es la siguiente a la última cumplida; si no, vuelve a 1.
  Al mostrarla, si la semana anterior a la actual no se cumplió, se ve 0.
- XP: 50 + 5/serie con reps + 20 si completó todas las series prescritas + 10 si todas llevan peso.
- PR: peso mayor que cualquier registro previo del mismo ejercicio (por nombre normalizado).
- Sesión libre: `Sesion.dia_id` nulo y series con `ejercicio_id` (catálogo); en programa, series con
  `ejercicio_prescrito_id`. Historial, PR, metas y "última vez" unen ambos por nombre normalizado
  (`metas.series_con_nombre`). Una sesión libre suma a la semana del programa si hay uno activo.
- Sin programa activo: semana de calendario lunes–domingo, cumplida con `SESIONES_SEMANA_LIBRE` (3).
  Bonus de 20 XP en libre si ≥ 3 ejercicios con ≥ 3 series (`xp.sesion_libre_completa`).
- RPE de 1 a 10 en pasos de 0.5. Canción del día: `musica.recomendacion_del_dia(fecha)`, rota artista a diario.

## Despliegue (Render)

- El job `desplegar` llama al deploy hook de Render con el digest de la imagen aprobada. Guía: `docs/06-nube.md`.
- Render fija `$PORT`; la imagen corre como usuario sin root y escribe solo en `/data` (efímero en el plan gratuito).
- **CSP estricta** (`_CSP` en `app/main.py`, `'self'`, sin `unsafe-inline`): nada de `<script>`/`<style>` en línea, CDNs,
  fuentes o imágenes externas sin añadirlas a la política. Los `style={{...}}` de React sí funcionan (CSSOM).
  Enlaces externos (Spotify) son navegación y no les afecta. La CSP y HSTS solo se envían con `COOKIE_SECURE=true`.
- **Fail secure:** `ENTORNO` vale `produccion` por defecto y entonces la API no arranca si `COOKIE_SECURE` no es `true` o si
  `SECRET_KEY` es la de por defecto o mide < 32 caracteres. En local, `backend/.env` necesita `ENTORNO=desarrollo`.
  Contraseñas iniciales (`ADMIN_PASSWORD`, `ATLETA_PASSWORD`) de ≥ 12 caracteres o tampoco arranca.
- Monitoreo y Render usan `/health` (también existe `/api/health`).
