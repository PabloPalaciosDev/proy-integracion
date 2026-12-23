# Check 1 — Propuesta y modelo de amenazas

**Asignatura:** Aplicaciones Seguras (postgrado) · Universidad Tecnológica de Panamá
**Módulo relacionado:** M1 — Seguridad desde el diseño (STRIDE)
**Revisión:** 3 (23/12/2026). Integra las revisiones 1 y 2 del equipo y las actualiza a la arquitectura final
(despliegue en Render) y al módulo de salud añadido para el proyecto.

> **Qué pide la guía en este check:** describir la aplicación (propósito, tipos de usuario, roles y datos),
> identificar los activos con su criticidad, dibujar el DFD con sus fronteras de confianza y construir la
> matriz STRIDE con al menos 12 amenazas (al menos una por categoría), cada una con su mitigación.
> **Evidencias a entregar:** (1) enlace a este archivo con el DFD como imagen; (2) nombre de la aplicación y
> una descripción de dos o tres líneas (sección 1.1).

---

## 1. Descripción de la aplicación

### 1.1 Nombre y descripción breve (evidencia 2 del check)

**Gym App — entrenamiento gamificado con datos de salud.**
Aplicación web progresiva (PWA) en la que un entrenador (administrador) asigna programas de entrenamiento y una
atleta registra sus sesiones, gana experiencia, rachas y logros, y lleva un registro de salud (peso, IMC, sueño,
hidratación, frecuencia cardiaca, dolor y un perfil con lesiones, alergias y condiciones médicas). Los datos de
salud son los que más merecen protección: se guardan cifrados y solo su dueña puede modificarlos.

### 1.2 Propósito

Motivar la constancia en el entrenamiento con gamificación (XP, niveles, rachas semanales, logros, metas) y dar
al entrenador la información necesaria —incluida la de salud— para ajustar las cargas sin poner en riesgo la
privacidad de la atleta. **Todos los datos del proyecto son ficticios** (regla B de la guía).

### 1.3 Tipos de usuario y roles

No hay registro público: las cuentas se crean por variables de entorno al arrancar (usuarios iniciales del
despliegue) o con la CLI de administración.

| Rol | Puede | No puede |
|---|---|---|
| **Administrador** (`admin`, entrenador) | Crear, importar (Excel/CSV), editar, borrar y asignar programas; listar atletas; **leer** el progreso, sesiones, metas y datos de salud de la atleta (`?usuario_id=`). Cada lectura de salud queda registrada. | Modificar o borrar registros de salud de la atleta; borrar un programa con sesiones registradas. |
| **Atleta** (`atleta`) | Ver su programa del día; entrenar con programa o libre; registrar series (peso, reps, RIR/RPE); finalizar o descartar sus sesiones; gestionar sus metas; registrar y borrar **su** información de salud. | Administrar programas o asignaciones; ver o modificar datos de otro usuario (respuesta 403/404). |
| **Operador técnico** (actor externo, no es un rol de la app) | Configurar las variables de entorno de Render, crear usuarios por CLI en desarrollo, aprobar despliegues en el entorno `production`. | No tiene acceso desde la interfaz web. |

Evidencia en el código: `backend/app/models.py` (`Rol`), `backend/app/auth.py` (`requiere_admin`,
`resolver_usuario_objetivo`), `backend/app/routers/*.py`, `backend/app/arranque.py`, `backend/app/cli.py`.

### 1.4 Datos que maneja

| Tipo de dato | Ejemplos | Sensibilidad |
|---|---|---|
| Credenciales | Nombre de usuario, hash Argon2id de la contraseña, versión de sesión | Alta |
| Sesión | JWT firmado (HS256) en cookie `HttpOnly` | Alta |
| Entrenamiento | Programas, días, ejercicios, series, peso, reps, RIR/RPE, notas de sesión | Media |
| Gamificación | XP, nivel, racha, logros, metas | Baja-media |
| **Salud (registro diario)** | Peso, cintura, FC en reposo, horas de sueño, agua, energía (1-5), dolor (0-10), **notas** | **Alta** (dato de salud) |
| **Salud (perfil)** | Altura, objetivo, **lesiones, alergias, condiciones médicas** | **Muy alta** (texto libre de carácter médico) |
| Secretos del sistema | `SECRET_KEY` (firma JWT), `DATOS_CLAVE` (cifrado de salud), contraseñas iniciales | Crítica |
| Eventos de seguridad | Tipo de evento, ids numéricos, IP, ruta (nunca contraseñas, tokens ni contenido de salud) | Media |

Los campos en negrita de texto libre (notas, lesiones, alergias, condiciones) se guardan **cifrados** en la base
de datos.

---

## 2. Arquitectura

| Capa | Tecnología | Detalle |
|---|---|---|
| Cliente | React + TypeScript + Vite, PWA | Borradores de entrenamiento en `localStorage`; caché offline de algunas respuestas GET con Workbox. Ambos se borran al cerrar sesión. |
| Servidor | FastAPI (Python 3.12) | Valida con Pydantic, consulta con SQLModel (ORM). Sirve la API bajo `/api` y la PWA compilada desde el mismo origen. |
| Persistencia | SQLite en `/data` | WAL y claves foráneas activas. En el plan gratuito de Render el disco es **efímero**. |
| Autenticación | Argon2id (pwdlib) + JWT HS256 en cookie `HttpOnly`, `Secure`, `SameSite=Lax` | El JWT lleva una versión de sesión que se invalida al cerrar sesión. |
| Despliegue | Imagen única Docker (usuario sin root) → GHCR → Render | El pipeline despliega el **digest** aprobado; Render termina TLS. |
| Cadena de suministro | GitHub (ruleset, CODEOWNERS), GitHub Actions, SonarQube Cloud, GHCR | Ver Check 5. |
| Externo | Spotify | Solo enlaces que abre el navegador; no hay integración por API ni credenciales. |

---

## 3. Activos y criticidad

C = confidencialidad, I = integridad, D = disponibilidad. **Criticidad alta** si su compromiso da acceso
privilegiado, expone datos personales o de salud, o interrumpe el servicio; **media** si el efecto es acotado;
**baja** si el contenido es público y fácil de sustituir.

| ID | Activo | C | I | D | Criticidad | Justificación |
|---|---|---|---|---|---|---|
| A1 | Usuarios y hashes de contraseña | Alta | Alta | Alta | **Alta** | Su exposición o alteración rompe la autenticación. |
| A2 | JWT, cookie de sesión y `SECRET_KEY` | Alta | Alta | Alta | **Alta** | Permiten suplantar a cualquier usuario. |
| A3 | Programas, días, ejercicios y asignaciones | Media | Alta | Alta | **Alta** | Un cambio no autorizado altera las rutinas prescritas. |
| A4 | Sesiones, series, metas, XP, rachas y logros | Media | Alta | Media | **Media** | Datos personales de entrenamiento; su alteración falsea el progreso. |
| A5 | **Datos de salud** (registros y perfil) | **Muy alta** | Alta | Media | **Alta** | Datos de salud: lesiones, alergias, condiciones médicas. |
| A6 | `DATOS_CLAVE` (clave de cifrado de salud) | Muy alta | Alta | Alta | **Alta** | Quien la tenga y copie la BD lee los datos de salud; si se pierde, se pierden los textos cifrados. |
| A7 | Base SQLite (`/data/gym.db`) | Alta | Alta | Alta | **Alta** | Concentra todos los datos; en Render gratuito no persiste entre despliegues. |
| A8 | API FastAPI y PWA servida | Media | Alta | Alta | **Alta** | Implementan los controles de acceso. |
| A9 | Código, dependencias, imagen en GHCR, workflows y secretos de GitHub | Alta | Alta | Alta | **Alta** | Una alteración en la cadena de suministro compromete producción. |
| A10 | Borradores y caché en el dispositivo | Media | Media | Baja | **Media** | Pueden contener series de entrenamiento de la última sesión. |
| A11 | Eventos de seguridad (logs de Render) | Media | Alta | Media | **Media** | Necesarios para detectar e investigar incidentes. |
| A12 | Catálogo de ejercicios y enlaces musicales | Baja | Media | Baja | **Baja** | Contenido público, fácil de restaurar. |
| A13 | Acceso a cuentas de GitHub, Render y SonarQube del equipo | Alta | Alta | Alta | **Alta** | Permite cambiar la versión desplegada o leer secretos. |

---

## 4. Diagrama de flujo de datos (DFD de nivel 1)

![DFD de Gym App en Render](img/dfd-gym-app.svg)

Versión PNG: [img/dfd-gym-app.png](img/dfd-gym-app.png).

**Notación:** rectángulos = entidades externas; elipses = procesos; líneas paralelas = almacenes de datos;
contornos rojos discontinuos = fronteras de confianza; flechas = flujos de datos.

### 4.1 Flujos

| ID | Origen ↔ destino | Datos / operación | Protección del flujo |
|---|---|---|---|
| F1 | E1 Administrador ↔ P1 PWA | Credenciales, programas, archivos XLSX/CSV, asignaciones, lectura de progreso y salud de la atleta | Interfaz local; toda decisión se valida en P3 |
| F2 | E2 Atleta ↔ P1 PWA | Credenciales, series, metas, **datos de salud** | Ídem |
| F3 | P1 ↔ D1 Almacenamiento local | Borradores de series, respuestas GET en caché offline | Se borran al cerrar sesión; los datos de salud no se guardan en caché |
| F4 | P1 ↔ P2 Borde Render | HTTPS: peticiones JSON, cookie de sesión, archivos | TLS de Render, HSTS, cookie `Secure` |
| F5 | P2 ↔ P3 FastAPI | Petición reenviada con `X-Forwarded-For` | Red interna de Render; la API valida `Origin` en métodos con efecto |
| F6 | P3 ↔ D2 SQLite | Consultas ORM parametrizadas; textos de salud **cifrados** | ORM, cifrado Fernet, claves foráneas |
| F7 | D3 Variables de entorno → P3 | `SECRET_KEY`, `DATOS_CLAVE`, usuarios iniciales, configuración | Secretos de Render; no salen al cliente ni a los logs |
| F8 | P3 → D4 Logs | Eventos de seguridad en JSON (login, 429, accesos denegados, lecturas del admin) | Sin contraseñas, tokens ni contenido de salud |
| F9 | E3 Equipo ↔ P4 GitHub | Commits, pull requests, aprobaciones | MFA, ruleset en `main`, CODEOWNERS |
| F10 | P4 → P5 Pipeline | Dispara el workflow en cada PR y push a `main` | Actions fijadas por SHA, permisos mínimos |
| F11 | P5 ↔ E5 SonarQube Cloud | Código fuente y cobertura → resultado del Quality Gate | `SONAR_TOKEN` como secreto |
| F12 | P5 → D5 GHCR | Imagen escaneada por Trivy, publicada tras aprobación | Entorno `production` con revisores; `GITHUB_TOKEN` con `packages: write` solo en ese job |
| F13 | P5 → P2 Render | Deploy hook con `imgURL=…@sha256:<digest>` | `RENDER_DEPLOY_HOOK` como secreto del entorno `production` |
| F14 | D5 GHCR → P3 | Render descarga la imagen exacta por digest | Inmutable por digest |
| F15 | P6 Monitoreo → P2 | `GET /api/health`, cabeceras y `/` cada 30 minutos | Solo lectura pública |
| F16 | P6 → E3 | Correo de GitHub si el monitoreo falla | Notificaciones de GitHub |
| F17 | P1 → E4 Spotify | Navegación a un enlace externo | No se envían datos de la app |

### 4.2 Fronteras de confianza

- **FT1 — Dispositivo del usuario.** Ni la interfaz, ni el almacenamiento local, ni las entradas son confiables.
  El servidor revalida autenticación, rol, propiedad del objeto y rangos de cada dato.
- **FT2 — Render (proveedor).** Termina TLS, aísla el host y la red. La aplicación no controla su configuración
  interna; por eso la cabecera `X-Forwarded-For` no se considera confiable por sí sola (ver S3).
- **FT3 — Contenedor de la aplicación.** Proceso FastAPI sin privilegios de root, base de datos y secretos.
  Los secretos nunca cruzan hacia FT1.
- **FT4 — Cadena de suministro.** GitHub, Actions, SonarQube Cloud y GHCR. Un cambio solo llega a FT3 si
  pasa los controles del pipeline y la aprobación del entorno `production`.
- **Servicios externos** (Spotify) quedan fuera del sistema.

---

## 5. Matriz STRIDE

S = suplantación · T = manipulación · R = repudio · I = divulgación de información · D = denegación de servicio ·
E = elevación de privilegios.

**Priorización cualitativa:** P (probabilidad) e I (impacto) de 1 a 3. Riesgo inherente = P × I:
1–2 bajo, 3–4 medio, 6 alto, 9 crítico. Es el riesgo **antes** de las mitigaciones; el estado de cada mitigación
se indica en la última columna y se verifica en el Check 3 (`docs/03-controles.md`).

| ID | STRIDE | Flujo / activo | Amenaza | P | I | Riesgo | Mitigación | Estado |
|---|---|---|---|---:|---:|---|---|---|
| S1 | S | F4/F5, A1 | Fuerza bruta o *credential stuffing* contra `/api/auth/login`. | 3 | 3 | 9 crítico | Argon2id; mensaje único de error; mismo tiempo de respuesta exista o no el usuario; límite de 5 intentos/min **por IP y por cuenta**; registro `login.fallido` y `login.bloqueado_rate_limit`. | Implementado |
| S2 | S | F7, A2 | Falsificar un JWT si se usa una clave débil o la de desarrollo. | 2 | 3 | 6 alto | La app no arranca en producción con `SECRET_KEY` por defecto o < 32 caracteres, ni con `COOKIE_SECURE=false`; solo `ENTORNO=desarrollo` relaja las reglas. Secreto en variables de Render. | Implementado |
| S3 | S | F5, A1 | Falsificar `X-Forwarded-For` para cambiar de IP aparente y eludir el límite por IP. | 2 | 3 | 6 alto | Límite adicional **por cuenta**, independiente de la IP; verificación del comportamiento de Render en el simulacro del Check 7. | Implementado (verificar en Render) |
| S4 | S | F4, A2 | Reutilizar una cookie robada después de que la víctima cerró sesión. | 2 | 3 | 6 alto | Cierre de sesión real: el JWT lleva una versión de sesión que se incrementa al hacer logout o cambiar la contraseña; los tokens anteriores dejan de valer. Cookie `HttpOnly` (no legible por JavaScript). | Implementado |
| T1 | T | F2/F6, A4 | Modificar una sesión de entrenamiento ajena cambiando su id. | 3 | 3 | 9 crítico | Verificación de propiedad en el servidor (`_sesion_propia`); pruebas de acceso por objeto. | Implementado |
| T2 | T | F1/F6, A3 | Alterar rutinas con entradas o importaciones no válidas. | 2 | 3 | 6 alto | Pydantic con tipos y rangos; importación solo para admin, con vista previa antes de guardar. | Implementado |
| T3 | T | F3, A10 | Borradores de una cuenta que aparecen o se envían desde otra en el mismo navegador. | 2 | 2 | 4 medio | Al cerrar sesión se borran los borradores (`gym-*`) y la caché offline; el servidor valida la propiedad. | Implementado |
| T4 | T | F6, A7 | Una migración de esquema daña registros. | 2 | 3 | 6 alto | Migración transaccional con copia previa de la BD y `PRAGMA foreign_key_check`; prueba con el esquema anterior. | Implementado |
| T5 | T | F2/F6, A5 | Modificar o borrar un registro de **salud** ajeno cambiando el id. | 3 | 3 | 9 crítico | Solo se escribe lo propio (el usuario sale del token, no del cuerpo); borrar un registro ajeno responde 404 igual que uno inexistente; ni el admin puede borrar. | Implementado |
| T6 | T | F4, A3/A5 | CSRF: un sitio ajeno hace que el navegador de la víctima envíe una petición con su cookie. | 2 | 3 | 6 alto | Cookie `SameSite=Lax`; la API rechaza métodos con efecto cuyo `Origin` no es el propio o con `Sec-Fetch-Site: cross-site`; CORS limitado al dominio. | Implementado |
| R1 | R | F1, A3/A11 | El admin niega haber creado o cambiado un programa. | 2 | 2 | 4 medio | Eventos de seguridad con id de usuario y hora UTC para login/logout; auditoría de cambios de programa pendiente (riesgo abierto, ver INFORME). | Parcial |
| R2 | R | F4, A11 | No poder reconstruir un ataque de fuerza bruta. | 2 | 2 | 4 medio | Eventos JSON `login.fallido`, `login.bloqueado_rate_limit` (con motivo ip/cuenta), `login.ok`, `logout`. | Implementado |
| R3 | R | F1, A5/A11 | El admin niega haber consultado los datos de salud de la atleta. | 2 | 3 | 6 alto | Cada lectura del admin genera `salud.lectura_admin` con `admin_id`, `objetivo_id` y recurso. | Implementado |
| I1 | I | F3, A10 | Datos de la sesión anterior visibles en caché de un navegador compartido. | 3 | 2 | 6 alto | Logout borra la caché `api-offline` y los borradores; la API responde `Cache-Control: no-store`; los datos de salud no están en la caché offline. | Implementado |
| I2 | I | F7/F9, A2/A6 | Publicar un secreto en el repositorio o en los logs. | 2 | 3 | 6 alto | `.gitignore` de `.env`; Gitleaks en el pipeline (todo el historial); secret scanning y push protection; lista de campos prohibidos en los logs. | Implementado |
| I3 | I | F7, A1 | Contraseña visible en el historial de la terminal o en la lista de procesos al usar la CLI. | 2 | 3 | 6 alto | La CLI ya no acepta `--password`: siempre la pide oculta. En Render, contraseñas iniciales como secretos. | Implementado |
| I4 | I | F6, A5/A7 | Una copia de la BD (o un respaldo) expone diagnósticos, lesiones y alergias. | 2 | 3 | 6 alto | Cifrado en reposo con Fernet (AES-128-CBC + HMAC-SHA256) de notas, lesiones, alergias y condiciones; clave en `DATOS_CLAVE`, fuera de la BD. | Implementado |
| I5 | I | F4, A8 | Fuga de información interna en errores o en la documentación de la API. | 2 | 2 | 4 medio | Manejador global de errores (500 genérico); `/api/docs` y `/api/openapi.json` apagados en producción. | Implementado |
| D1 | D | F4, A8 | Saturar el login o bloquear cuentas con intentos masivos. | 3 | 2 | 6 alto | Límite por IP y por cuenta con ventana de 60 s; tope de 10 000 claves en memoria con purga. El bloqueo por cuenta dura solo un minuto. | Implementado |
| D2 | D | F1, A8 | XLSX que se descomprime a cientos de MB (bomba ZIP). | 2 | 3 | 6 alto | Límite de 2 MB comprimido, 20 MB descomprimido y 200 entradas, comprobado **antes** de abrirlo; máximo de filas y columnas leídas. | Implementado |
| D3 | D | F6, A7 | Pérdida de la base de datos (disco efímero de Render gratuito). | 3 | 2 | 6 alto | Riesgo aceptado para la demo con datos ficticios; los usuarios iniciales se recrean en cada arranque. En producción real: disco persistente o PostgreSQL gestionado con copias. | Aceptado |
| E1 | E | F4, A3 | Una atleta llama a endpoints de administrador. | 3 | 3 | 9 crítico | `AdminDep`/`requiere_admin` en el servidor (403); el rol se lee de la BD, no del cliente. | Implementado |
| E2 | E | F4, A4/A5 | Una atleta lee datos de otro usuario con `?usuario_id=`. | 3 | 3 | 9 crítico | `resolver_usuario_objetivo`: solo el admin puede consultar a otro; la atleta recibe 403 y queda `acceso.denegado`. | Implementado |
| E3 | E | F10/F12/F14, A9 | Dependencia, Action o imagen comprometida llega a producción. | 2 | 3 | 6 alto | Lockfiles; pip-audit y npm audit; Dependabot; Actions fijadas por SHA; Trivy; SBOM; despliegue por digest; aprobación en `production`; contenedor sin root. | Implementado |
| E4 | E | F9, A13 | Un integrante (o una cuenta robada) fusiona código sin revisión. | 2 | 3 | 6 alto | Ruleset en `main` sin bypass: PR obligatorio, aprobación de otro integrante, CODEOWNERS y checks obligatorios. | Implementado al configurar GitHub (ver guía) |

**Cobertura:** 25 amenazas — S = 4, T = 6, R = 3, I = 5, D = 3, E = 4. Supera el mínimo de 12 con al menos una por
categoría.

---

## 6. Prioridades para el desarrollo seguro (lista de tareas del Check 3)

Las mitigaciones de la matriz son la lista de tareas del Check 3, como indica la guía. Orden de prioridad:

1. **Riesgo crítico (9):** S1, T1, T5, E1, E2 → autenticación robusta y control de acceso por rol y por objeto.
2. **Sesión y secretos:** S2, S4, I2, I3 → configuración segura obligatoria, cierre de sesión real, secretos fuera del código.
3. **Datos de salud:** I4, R3, T5 → cifrado en reposo y auditoría del acceso del administrador.
4. **Navegador:** T3, T6, I1 → CSRF, limpieza de borradores y caché.
5. **Disponibilidad:** D1, D2 → límites de intentos e importación.
6. **Cadena de suministro:** E3, E4 → pipeline (Check 5) y ruleset.

El estado de cada control y el enlace a su implementación están en [03-controles.md](03-controles.md).

---

## 7. Referencias

- Consigna: *Proyecto Integrador — Del diseño a la operación (Semestral)*, Check 1.
- Microsoft, *STRIDE threat model*; material del Módulo 1 del curso.
- Código: `backend/app/` y `frontend/src/` del repositorio.
