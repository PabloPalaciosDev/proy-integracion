# Check 3 — Desarrollo seguro (con apoyo de IA)

**Módulo relacionado:** M3 — Desarrollo seguro de aplicaciones
**Objetivo (guía):** construir la aplicación con los controles de seguridad desde el inicio.

> **Qué pide la guía:** contraseñas con Argon2id o bcrypt; sesiones seguras (cookie `HttpOnly`, `Secure` y
> `SameSite` o tokens con expiración corta) y cierre de sesión real; control de acceso en el servidor por rol y
> por objeto; validación de entradas y consultas parametrizadas u ORM; protección CSRF si se usan cookies y
> límite de intentos en el inicio de sesión; errores sin detalles internos y secretos solo en variables de
> entorno; `USO_DE_IA.md` completo.
> **Evidencias a entregar:** (1) enlace al repositorio y a este documento, con la tabla *control → enlace
> permanente a las líneas de código*; (2) enlace a [`USO_DE_IA.md`](../USO_DE_IA.md).

Repositorio: <https://github.com/PabloPalaciosDev/proy-integracion>

---

## 1. Marco teórico de cada requisito

### 1.1 Contraseñas
Una contraseña nunca se guarda: se guarda el resultado de una función de derivación **lenta y con sal**.
MD5 y SHA-1 son rápidos (miles de millones de intentos por segundo en GPU) y no sirven para contraseñas.
**Argon2id** (ganador de la Password Hashing Competition, recomendado por OWASP) es *memory-hard*: cada intento
exige memoria, lo que encarece los ataques con GPU/ASIC. La sal aleatoria por contraseña impide las tablas
precalculadas. Además, para no revelar si un usuario existe (enumeración), se calcula un hash aunque el usuario no
exista y se responde siempre el mismo mensaje.

### 1.2 Sesiones
El servidor emite un **JWT firmado** (HS256) que identifica al usuario y caduca (`exp`). Viaja en una cookie con:
`HttpOnly` (JavaScript no puede leerla, lo que reduce el robo por XSS), `Secure` (solo por HTTPS) y
`SameSite=Lax` (el navegador no la envía en peticiones POST iniciadas desde otro sitio).
Un JWT es válido por sí mismo hasta que caduca: borrar la cookie **no** lo invalida si alguien lo copió. Por eso
el **cierre de sesión real** necesita estado en el servidor: guardamos una *versión de sesión* por usuario, la
metemos en el token y la incrementamos al cerrar sesión o cambiar la contraseña.

### 1.3 Control de acceso
Se decide siempre en el servidor, en cada petición (el cliente es la frontera FT1, no confiable):
- **Por rol** (RBAC): solo `admin` crea o asigna programas.
- **Por objeto**: aunque el rol sea correcto, el recurso debe pertenecer al usuario. Cambiar un id en la URL
  (IDOR, CWE-639) no debe dar acceso. Respondemos 404 para recursos ajenos, igual que si no existieran, para no
  revelar qué ids existen.

### 1.4 Validación de entradas y consultas parametrizadas
Toda entrada se valida por **lista blanca** (tipo, rango, longitud) con Pydantic antes de usarse. Las consultas
se hacen con el ORM SQLModel, que envía los valores como parámetros separados del SQL: una comilla en un nombre es
un dato, no código (previene la inyección SQL, CWE-89).

### 1.5 CSRF y límite de intentos
**CSRF** (CWE-352): un sitio malicioso hace que el navegador de la víctima envíe una petición con su cookie.
Defensas en capas: `SameSite=Lax` + verificación del encabezado `Origin` (lo pone el navegador y la página no
puede falsificarlo) + `Sec-Fetch-Site` + CORS limitado al dominio.
**Límite de intentos** (CWE-307): ventana deslizante de 60 s con máximo 5 intentos por IP **y** por cuenta; el
límite por cuenta resiste ataques distribuidos en muchas IP.

### 1.6 Errores y secretos
Un error no controlado puede revelar rutas, versiones o consultas (CWE-209). Un manejador global responde un
mensaje genérico y registra solo el tipo de error en el servidor. Los secretos (`SECRET_KEY`, `DATOS_CLAVE`,
contraseñas iniciales) se leen de **variables de entorno** (Render y GitHub Secrets) y nunca están en el código;
Gitleaks lo verifica en cada commit. La aplicación falla al arrancar si la configuración de producción es insegura
(*fail secure*).

### 1.7 Datos de salud
Además de lo que pide la guía, los textos de salud se **cifran en reposo** con Fernet (AES-128-CBC + HMAC-SHA256):
una copia de la base de datos no revela lesiones, alergias ni condiciones médicas sin la clave `DATOS_CLAVE`.

---

## 2. Tabla de controles → enlaces permanentes

Los enlaces apuntan a las líneas exactas del commit `COMMIT_SHA` (ver la sección 4 para fijarlo).

| # | Requisito de la guía | Control implementado | Líneas de código (enlace permanente) |
|---|---|---|---|
| 1 | 1. Contraseñas | Hash **Argon2id** (pwdlib, parámetros recomendados); nunca texto plano, MD5 ni SHA-1 | [auth.py L19-L27](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L19-L27) |
| 2 | 1. Contraseñas | Mismo trabajo de hash exista o no el usuario y mensaje único «Usuario o contraseña incorrectos» (no revela si el usuario existe) | [auth.py L31-L43](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L31-L43) |
| 3 | 1. Contraseñas | Contraseñas iniciales de Render: mínimo 12 caracteres o la app no arranca; nunca se escriben en logs | [arranque.py L21-L48](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/arranque.py#L21-L48) |
| 4 | 1. Contraseñas | CLI: la contraseña se pide oculta y con confirmación; no se acepta como argumento | [cli.py L21-L26](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/cli.py#L21-L26) |
| 5 | 2. Sesiones | JWT firmado con expiración (`exp` obligatorio) en cookie `HttpOnly`, `Secure` y `SameSite=Lax` | [auth.py L46-L62](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L46-L62) |
| 6 | 2. Sesiones | **Cierre de sesión real**: el JWT lleva la versión de sesión; el logout la incrementa y el token deja de valer en el servidor | [auth.py L79-L96](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L79-L96), [auth.py L102-L106](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L102-L106), [routers/auth.py L52-L62](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/auth.py#L52-L62) |
| 7 | 2. Sesiones | El logout borra la cookie con los mismos atributos | [auth.py L65-L72](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L65-L72) |
| 8 | 2. Sesiones | Cambiar la contraseña cierra todas las sesiones | [cli.py L47-L59](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/cli.py#L47-L59) |
| 9 | 2. Sesiones | Al cerrar sesión se borran borradores y caché offline del navegador | [almacen.ts L28-L41](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/frontend/src/almacen.ts#L28-L41), [hooks/useAuth.ts L39-L48](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/frontend/src/hooks/useAuth.ts#L39-L48) |
| 10 | 3. Control de acceso | Por **rol** en el servidor: `AdminDep`/`requiere_admin` → 403 | [auth.py L109-L115](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L109-L115) |
| 11 | 3. Control de acceso | Por **objeto**: cada quien ve lo suyo; solo el admin consulta a otro con `?usuario_id=` | [auth.py L118-L128](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L118-L128) |
| 12 | 3. Control de acceso | Salud: borrar un registro ajeno → 404 igual que inexistente (ni el admin) | [routers/salud.py L113-L121](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/salud.py#L113-L121) |
| 13 | 3. Control de acceso | Salud: el admin solo lee y cada lectura queda auditada | [routers/salud.py L26-L30](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/salud.py#L26-L30) |
| 14 | 4. Validación y consultas | Validación de rangos y longitudes con Pydantic (peso 20–400 kg, FC 25–220, dolor 0–10, textos ≤ 1000) | [schemas.py L374-L399](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/schemas.py#L374-L399) |
| 15 | 4. Validación y consultas | ORM SQLModel: consultas parametrizadas, sin SQL armado con texto | [routers/salud.py L74-L89](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/salud.py#L74-L89) |
| 16 | 4. Validación y consultas | Importación Excel: límites antes de descomprimir (bomba ZIP) y de filas/columnas | [services/importador.py L146-L153](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/services/importador.py#L146-L153), [services/importador.py L156-L170](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/services/importador.py#L156-L170) |
| 17 | 4. Validación y consultas | Archivos estáticos: sin salir de la carpeta (`../`) ni tapar `/api` | [estaticos.py L11-L36](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/estaticos.py#L11-L36) |
| 18 | 5. CSRF y límite de intentos | **CSRF**: rechaza métodos con efecto cuyo `Origin` no es el propio o con `Sec-Fetch-Site: cross-site`; CORS acotado | [main.py L39-L45](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L39-L45), [main.py L73-L98](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L73-L98) |
| 19 | 5. CSRF y límite de intentos | **Límite de intentos**: 5 por minuto por IP **y** por cuenta; 429 y evento de seguridad | [auth.py L131-L162](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/auth.py#L131-L162), [routers/auth.py L21-L49](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/auth.py#L21-L49) |
| 20 | 6. Errores y secretos | Errores sin detalles internos: manejador global que responde 500 genérico | [main.py L101-L105](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L101-L105) |
| 21 | 6. Errores y secretos | Secretos solo en variables de entorno (`SECRET_KEY`, `DATOS_CLAVE`, contraseñas iniciales) | [config.py L28-L52](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/config.py#L28-L52) |
| 22 | 6. Errores y secretos | La app no arranca con configuración insegura en producción | [config.py L61-L76](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/config.py#L61-L76) |
| 23 | 6. Errores y secretos | Documentación interactiva de la API apagada en producción | [main.py L28-L37](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L28-L37) |
| 24 | Datos de salud | Cifrado en reposo (Fernet) de notas, lesiones, alergias y condiciones | [cifrado.py L19-L49](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/cifrado.py#L19-L49), [routers/salud.py L59-L71](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/routers/salud.py#L59-L71) |
| 25 | Defensa en profundidad | CSP estricta, HSTS, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `no-store` | [main.py L64-L68](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L64-L68), [main.py L73-L98](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/main.py#L73-L98) |
| 26 | Defensa en profundidad | Registro de eventos de seguridad sin datos sensibles | [seguridad.py L26-L31](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/app/seguridad.py#L26-L31) |
| 27 | Defensa en profundidad | Contenedor sin root (uid 10001) | [Dockerfile L31-L32](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/Dockerfile#L31-L32) |

---

## 3. Pruebas automáticas que demuestran los controles

Se ejecutan en el job `Backend (ruff + pytest)` del pipeline en cada pull request.

| Archivo | Qué demuestra |
|---|---|
| [test_auth.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/tests/test_auth.py) | Cookie `HttpOnly`/`Secure`/`SameSite`, login correcto e incorrecto, token inválido, hash Argon2 (no texto plano), límite de intentos, sin registro público, configuración de producción. |
| [test_permisos.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/tests/test_permisos.py) | 401 sin sesión, 403 para la atleta en funciones de admin y al consultar a otro usuario. |
| [test_salud.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/tests/test_salud.py) | Cifrado verificado en la BD, IDOR, rangos, CSRF, cabeceras, auditoría de lecturas del admin, logs sin secretos, fuerza bruta registrada y detenida, `/health` en la raíz. |
| [test_controles.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/tests/test_controles.py) | Logout real (revocación en todos los dispositivos), configuración insegura que no arranca, usuarios iniciales, CLI sin contraseña en argumentos, bomba ZIP, límite por cuenta, error 500 genérico, acceso por objeto a sesiones de entrenamiento (404 a otro usuario). |
| [test_estaticos.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/backend/tests/test_estaticos.py) | La PWA no permite recorrer directorios ni tapa la API. |

Total: 141 pruebas en verde al cierre de este documento.

---

## 4. Cómo se fijan los enlaces permanentes

La guía pide enlaces permanentes (GitHub → archivo → seleccionar líneas → *Copy permalink*). Para no copiar 30
enlaces a mano, la tabla usa el marcador `COMMIT_SHA`. Cuando el código esté en `main`:

```powershell
git checkout main; git pull
$sha = git rev-parse HEAD
(Get-Content docs\03-controles.md -Raw) -replace 'COMMIT_SHA', $sha | Set-Content docs\03-controles.md -NoNewline -Encoding utf8
```

Después, abre dos o tres enlaces y comprueba que resaltan las líneas correctas. El cambio se sube con un pull
request, como cualquier otro.

---

## 5. Evidencias que requieren captura

| Captura | Archivo | Cómo obtenerla |
|---|---|---|
| Cookie con `HttpOnly`, `Secure` y `SameSite=Lax` | `docs/evidencias/03-cookie.png` | En la URL de Render: iniciar sesión → DevTools → Application → Cookies → `gym_session`. **No** muestres el valor completo del token. |
| Logout real | `docs/evidencias/03-logout-401.png` | DevTools → Network: tras cerrar sesión, `GET /api/auth/me` responde 401. |
| Datos locales borrados | `docs/evidencias/03-sin-datos-locales.png` | DevTools → Application → Local Storage y Cache Storage vacíos tras el logout. |
| Atleta sin permiso | `docs/evidencias/03-403.png` | Como atleta, `GET /api/salud/perfil?usuario_id=1` → 403. |
| Pruebas en verde | `docs/evidencias/03-pytest.png` | Job `Backend (ruff + pytest)` de una ejecución del pipeline. |

---

## 6. Uso de IA

El detalle de herramientas, tareas, prompts y correcciones está en [USO_DE_IA.md](https://github.com/PabloPalaciosDev/proy-integracion/blob/COMMIT_SHA/USO_DE_IA.md).
