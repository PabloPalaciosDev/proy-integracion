# Check 2 — Análisis de vulnerabilidades

**Asignatura:** Aplicaciones Seguras (postgrado) · Universidad Tecnológica de Panamá
**Módulo relacionado:** M2 — OWASP Top 10, CWE y CVSS
**Revisión:** 3 (23/12/2026). Integra las revisiones 1 y 2 del equipo (H01–H07), añade los hallazgos del
módulo de salud (H08–H10) y registra el estado de cada uno después del Check 3.

> **Qué pide la guía en este check:** revisar la aplicación contra cada categoría del OWASP Top 10 vigente (si
> aplica, cómo podría explotarse y qué control la previene); documentar al menos 5 riesgos o hallazgos concretos
> con su CWE y su puntuación CVSS (vector completo y puntaje); y priorizar qué se corrige primero y por qué.
> **Evidencia a entregar:** enlace a este archivo con la revisión OWASP y la tabla de hallazgos (CWE, CVSS,
> prioridad).

---

## 1. Objetivo, alcance y metodología

- **Objetivo:** anticipar cómo se podría atacar Gym App y cuánto importa cada riesgo, para ordenar el trabajo
  del Check 3.
- **Alcance:** código del backend (`backend/app`), frontend (`frontend/src`, `vite.config.ts`), `Dockerfile`,
  workflows de `.github/` y documentación. Despliegue objetivo: Render con imagen única.
- **Método:** revisión manual del código contra OWASP Top 10:2025, clasificación con CWE y puntuación con
  **CVSS v3.1** (métrica base). Todos los puntajes se recalcularon con la fórmula oficial de FIRST.
- **Clasificación de la evidencia** (de la revisión del equipo):
  - *Observado:* patrón o falta de control visto directamente en archivos.
  - *Condicionado:* la explotación depende de una configuración o precondición.
  - *Riesgo previsto:* no hay evidencia suficiente para afirmar que la vulnerabilidad exista.
- **Escala CVSS v3.1:** 0 ninguna · 0.1–3.9 baja · 4.0–6.9 media · 7.0–8.9 alta · 9.0–10 crítica.
- Las puntuaciones son **estimaciones del escenario descrito**, no pruebas de explotación ni CVE confirmados.
  Toda prueba se hace solo contra la aplicación del equipo (regla B de la guía).

---

## 2. Revisión OWASP Top 10:2025

| Categoría | ¿Aplica? | Cómo podría explotarse en Gym App | Control que lo previene | Hallazgos |
|---|---|---|---|---|
| **A01 — Pérdida de control de acceso** | Sí | Una atleta cambia `usuario_id` o el id de un registro para leer o borrar datos ajenos (IDOR); llama a endpoints de admin; un sitio ajeno envía peticiones con su cookie (CSRF). | `requiere_admin` (403), `resolver_usuario_objetivo`, `_sesion_propia`, propiedad en salud (404 uniforme), validación de `Origin`/`Sec-Fetch-Site`, `SameSite=Lax`, CORS limitado. | H03, H06, H10 |
| **A02 — Configuración de seguridad incorrecta** | Sí | Arrancar en producción con cookie sin `Secure`, clave por defecto o documentación de la API expuesta; cabeceras de seguridad ausentes. | `validar_produccion()` impide arrancar con configuración insegura; `/api/docs` apagado; CSP, HSTS, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`; sin modo debug (uvicorn sin `--reload`). | H01 |
| **A03 — Fallas en la cadena de suministro de software** | Sí | Dependencia con CVE, Action alterada, imagen base vulnerable o imagen sustituida entre el escaneo y producción. | Lockfiles (`uv.lock`, `package-lock.json`), pip-audit, npm audit, Dependabot, Actions fijadas por SHA, Trivy, SBOM, despliegue por digest, aprobación en `production`. | — (controles del Check 5) |
| **A04 — Fallas criptográficas** | Sí | JWT firmado con clave conocida; datos de salud legibles en una copia de la BD; tráfico sin TLS. | Argon2id para contraseñas; `SECRET_KEY` ≥ 32 caracteres obligatoria; cifrado Fernet de los textos de salud; HTTPS de Render + HSTS + cookie `Secure`. | H01, H08 |
| **A05 — Inyección** | Sí | SQL inyectado en nombres, notas o búsquedas; XSS almacenado en notas de salud o nombres de ejercicio. | SQLModel (consultas parametrizadas, sin SQL en texto); Pydantic con tipos y longitudes; React escapa el contenido; CSP sin `unsafe-inline`. El único SQL escrito a mano son `PRAGMA` fijos (`db.py`) y las migraciones (`migraciones.py`), que usan nombres de tablas y columnas del propio esquema, nunca entradas del usuario. No hay `dangerouslySetInnerHTML` ni `innerHTML` en el frontend. | — |
| **A06 — Diseño inseguro** | Sí | Borradores locales sin separación por usuario; lógica de importación que materializa el archivo antes de limitarlo. | Limpieza de datos locales al cerrar sesión; límites de importación antes de abrir; modelo de amenazas del Check 1. | H04, H05 |
| **A07 — Fallas de autenticación** | Sí | Token válido después del logout; fuerza bruta distribuida en varias IP; contraseñas en argumentos de consola. | Revocación por versión de sesión; límite por IP **y por cuenta**; mensajes genéricos; sin registro público; CLI solo con contraseña oculta; usuarios iniciales con contraseña ≥ 12 caracteres. | H02, H07, H09 |
| **A08 — Fallas de integridad del software o de los datos** | Sí | Desplegar una imagen no aprobada; aceptar como válidos datos locales manipulados. | Digest inmutable aprobado en `production`; el servidor revalida todo lo que viene del cliente; vista previa en la importación. | — |
| **A09 — Fallas en el registro y las alertas de seguridad** | Sí | Ataque de fuerza bruta o lectura masiva de datos de salud sin dejar rastro. | Eventos JSON (`login.*`, `logout`, `acceso.denegado`, `csrf.bloqueado`, `salud.lectura_admin`, `error.interno`) sin datos sensibles; workflow Monitoreo con correo de GitHub. | — (controles del Check 7) |
| **A10 — Manejo inadecuado de condiciones excepcionales** | Sí | Un error no controlado devuelve la traza con rutas internas; un archivo anómalo agota la memoria. | Manejador global que responde 500 genérico y registra solo el tipo de error; límites de importación; migraciones transaccionales. | H05 |

---

## 3. Tabla de hallazgos (CWE, CVSS y prioridad)

| ID | Hallazgo | CWE | OWASP | Vector CVSS v3.1 | Puntaje | Prioridad | Estado tras el Check 3 |
|---|---|---|---|---|---:|---|---|
| H01 | Clave JWT de desarrollo aceptada si la cookie no es `Secure` | [CWE-321](https://cwe.mitre.org/data/definitions/321.html) | A04 / A02 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N` | **9.1 crítica** | P1 | **Corregido** |
| H02 | JWT sigue siendo válido después del logout | [CWE-1465](https://cwe.mitre.org/data/definitions/1465.html) | A07 | `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4 alta** | P1 | **Corregido** |
| H09 | Límite de intentos solo por IP (eludible rotando IP o falsificando `X-Forwarded-For`) | [CWE-307](https://cwe.mitre.org/data/definitions/307.html) | A07 | `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N` | **7.4 alta** | P1 | **Corregido** |
| H10 | IDOR en registros de salud (leer o borrar los de otro usuario) | [CWE-639](https://cwe.mitre.org/data/definitions/639.html) | A01 | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:L/A:N` | **7.1 alta** | P1 | **Prevenido por diseño** |
| H07 | Contraseña pasada como argumento de la CLI | [CWE-214](https://cwe.mitre.org/data/definitions/214.html) | A07 | `CVSS:3.1/AV:L/AC:H/PR:L/UI:R/S:U/C:H/I:H/A:N` | **6.0 media** | P2 | **Corregido** |
| H05 | XLSX que consume memoria/CPU antes de aplicar el límite de filas | [CWE-409](https://cwe.mitre.org/data/definitions/409.html) | A10 / A06 | `CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:N/I:N/A:H` | **4.9 media** | P2 | **Corregido** |
| H04 | Borradores locales no asociados al usuario | [CWE-922](https://cwe.mitre.org/data/definitions/922.html) | A06 | `CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:L/I:L/A:N` | **4.4 media** | P1 (privacidad) | **Corregido** |
| H08 | Datos de salud en texto plano en la base de datos | [CWE-312](https://cwe.mitre.org/data/definitions/312.html) | A04 | `CVSS:3.1/AV:L/AC:L/PR:H/UI:N/S:U/C:H/I:N/A:N` | **4.4 media** | P1 (dato de salud) | **Prevenido por diseño** |
| H03 | Caché del navegador con respuestas privadas tras el logout | [CWE-525](https://cwe.mitre.org/data/definitions/525.html) | A01 | `CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:L/I:N/A:N` | **3.3 baja** | P1 (privacidad) | **Corregido** |
| H06 | Protección CSRF solo por `SameSite` | [CWE-352](https://cwe.mitre.org/data/definitions/352.html) | A01 | `CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:N/I:N/A:L` | **3.1 baja** | P1 (requisito del Check 3) | **Corregido** |

Diez hallazgos (la guía pide al menos cinco). La tabla está ordenada por puntaje; la columna *Prioridad* ordena el
trabajo (sección 5).

---

## 4. Detalle de cada hallazgo

Cada ficha conserva la evidencia original (revisión del equipo sobre el código anterior al Check 3) y añade la
corrección aplicada y la prueba que la verifica.

### H01 — Clave JWT de desarrollo aceptada en una configuración insegura (CWE-321, 9.1)

- **Evidencia (observado/condicionado):** `backend/app/config.py` tenía una clave por defecto y
  `validar_produccion()` solo la rechazaba cuando `cookie_secure=True`. Con `COOKIE_SECURE=false` la app
  arrancaba con la clave pública del repositorio.
- **Escenario:** si producción se configurara con la cookie sin `Secure` y sin clave propia, cualquiera podría
  firmar un JWT de administrador.
- **CVSS:** AV:N, AC:L, PR:N, UI:N, S:U; C:H e I:H por acceso administrativo completo; A:N.
- **Corrección:** nueva variable `ENTORNO` con valor por defecto `produccion`. En producción la app **no arranca**
  si `COOKIE_SECURE` no es `true`, si `SECRET_KEY` es la de ejemplo o mide menos de 32 caracteres, o si
  `ENTORNO` tiene un valor desconocido. Solo `ENTORNO=desarrollo`, declarado de forma explícita, relaja las reglas.
- **Verificación:** `tests/test_controles.py::test_configuracion_insegura_no_arranca` (5 casos) y
  `tests/test_auth.py::test_produccion_exige_secret_key`.

### H02 — JWT no revocado al cerrar sesión (CWE-1465, 7.4)

- **Evidencia (observado):** `logout` solo borraba la cookie; `usuario_actual` validaba firma y expiración sin
  ningún mecanismo de revocación; expiración por defecto de 30 días.
- **Escenario:** un token copiado (equipo compartido, malware, proxy) seguía siendo válido después del logout.
- **CVSS:** AV:N; AC:H porque requiere obtener antes un token válido; PR:N; UI:N; C:H/I:H para un token de admin.
- **Corrección:** el JWT incluye `ver`, la versión de sesión del usuario (`Usuario.sesion_version`). El logout y
  el cambio de contraseña la incrementan: todos los tokens anteriores dejan de valer, en todos los dispositivos.
  Además se exige `exp` y `sub` en el token y la expiración por defecto bajó a 7 días.
- **Verificación:** `test_logout_revoca_el_token_en_el_servidor`, `test_logout_cierra_las_demas_sesiones`,
  `test_token_sin_exp_rechazado`.

### H09 — Límite de intentos solo por IP (CWE-307, 7.4)

- **Evidencia (observado):** el limitador usaba la IP del cliente como única clave. Uvicorn, arrancado con
  `--forwarded-allow-ips '*'`, toma la **primera** IP de `X-Forwarded-For`; según cómo el proxy de Render trate
  esa cabecera, un atacante podría elegir esa IP. Sin necesidad de falsificar nada, una red de bots con muchas
  IP también eludiría el límite.
- **CVSS:** AV:N; AC:H (requiere muchas IP o un proxy permisivo y una contraseña débil); C:H/I:H si se adivina la
  contraseña del admin.
- **Corrección:** doble límite, por IP **y por cuenta** (nombre normalizado). El de cuenta frena el ataque
  aunque cambie la IP. El nombre no se registra en los logs. Tope de 10 000 claves en memoria con purga de las
  caducadas, para que claves inventadas no agoten la RAM.
- **Verificación:** `test_limite_por_cuenta_aunque_cambie_la_ip`, `test_limitador_purga_claves_viejas`,
  `test_fuerza_bruta_queda_registrada_y_se_detiene`. En Render se comprueba además en el simulacro del
  Check 7 enviando un `X-Forwarded-For` falso.

### H10 — IDOR en los registros de salud (CWE-639, 7.1)

- **Riesgo previsto al diseñar el módulo de salud:** endpoints con id en la URL (`DELETE /salud/registros/{id}`)
  y consulta por `?usuario_id=`.
- **CVSS:** AV:N, AC:L, PR:L (cuenta de atleta), C:H (datos de salud de otra persona), I:L (borrado de registros).
- **Control desde el diseño:** el usuario se toma siempre del token, nunca del cuerpo; las escrituras solo
  afectan a lo propio; borrar un registro ajeno responde **404 igual que uno inexistente** (no revela qué ids
  existen), ni siquiera el admin puede hacerlo; la atleta recibe 403 al consultar otro `usuario_id`; cada
  lectura del admin queda en `salud.lectura_admin`.
- **Verificación:** `test_idor_no_puede_borrar_registro_ajeno`, `test_atleta_no_lee_salud_de_otro`,
  `test_admin_lee_y_queda_auditado`.

### H07 — Contraseña como argumento de la CLI (CWE-214, 6.0)

- **Evidencia (condicionado):** `cli.py` aceptaba `--password`; con esa opción no usaba `getpass`.
- **Escenario:** la contraseña queda en el historial de la terminal y es visible en la lista de procesos para
  otro usuario local.
- **CVSS:** AV:L, AC:H, PR:L, UI:R (el operador debe usar la opción), C:H/I:H si es la cuenta de admin.
- **Corrección:** se eliminó `--password`; la CLI siempre pide la contraseña oculta y con confirmación. Para
  Render, las contraseñas iniciales llegan como secretos del entorno (`ADMIN_PASSWORD`, `ATLETA_PASSWORD`).
- **Verificación:** `test_cli_rechaza_password_como_argumento`.

### H05 — Importación XLSX con consumo excesivo de recursos (CWE-409, 4.9)

- **Evidencia (riesgo razonado):** el límite de 2 MB se aplicaba al archivo comprimido y `leer_xlsx` creaba la
  lista completa de filas antes de que se comprobara el máximo de 2000.
- **CVSS:** AV:N, AC:L, PR:H (solo admin), A:H (un proceso único podría caer).
- **Corrección:** antes de abrir el Excel se inspecciona el ZIP: máximo 200 entradas y 20 MB descomprimidos. Al
  leer, se materializan como mucho `2 × 2000 + 1` filas y 30 columnas.
- **Verificación:** `test_bomba_de_descompresion_se_rechaza_antes_de_abrir`, `test_demasiadas_entradas_zip`,
  `test_no_es_un_zip`.

### H04 — Borradores locales no asociados al usuario (CWE-922, 4.4)

- **Evidencia (observado):** la clave del borrador dependía solo del día (`gym-borrador-<diaId>`) y el logout
  no limpiaba `localStorage`.
- **CVSS:** AV:L, AC:L, PR:N, UI:R, C:L/I:L.
- **Corrección:** al cerrar sesión se borran todas las claves `gym-*` de `localStorage`
  (`limpiarDatosLocales` en `frontend/src/almacen.ts`, llamado desde `useLogout`).
- **Verificación:** manual (sección de evidencias del Check 3): iniciar sesión, anotar una serie sin terminar,
  cerrar sesión y comprobar en DevTools → Application → Local Storage que no quedan claves `gym-*`.

### H08 — Datos de salud en texto plano (CWE-312, 4.4)

- **Riesgo previsto al diseñar el módulo de salud.**
- **CVSS:** AV:L, AC:L, PR:H (hace falta acceso a la BD o a un respaldo), C:H.
- **Control desde el diseño:** notas, lesiones, alergias y condiciones se cifran con Fernet antes de guardarse;
  la clave (`DATOS_CLAVE`) vive en las variables de entorno, no en la BD. Un dato manipulado o cifrado con otra
  clave se devuelve como vacío, sin error que revele información.
- **Verificación:** `test_perfil_se_guarda_cifrado_en_bd`, `test_registro_upsert_y_notas_cifradas`,
  `test_cifrado_ida_y_vuelta`.

### H03 — Caché persistente de respuestas autenticadas (CWE-525, 3.3)

- **Evidencia (observado):** Workbox guardaba respuestas de perfil, progreso y metas en la caché `api-offline`
  durante 7 días; el logout solo limpiaba la memoria de React Query.
- **CVSS:** AV:L, AC:L, PR:N, UI:R, C:L.
- **Corrección:** el logout borra la caché `api-offline`; la API responde `Cache-Control: no-store`; las rutas
  de salud no están en la lista de rutas cacheadas.
- **Verificación:** `test_cabeceras_de_seguridad` (no-store) y manual: DevTools → Application → Cache Storage
  vacío tras el logout.

### H06 — Protección CSRF incompleta (CWE-352, 3.1)

- **Evidencia (observado):** solo `SameSite=Lax` y CORS; sin validación explícita de origen.
- **CVSS:** AV:N, AC:H (requiere un origen del mismo sitio), UI:R, A:L.
- **Corrección:** middleware que rechaza (403 y evento `csrf.bloqueado`) los métodos POST/PUT/PATCH/DELETE
  cuyo `Origin` no coincide con el host o el dominio configurado, o que llegan con `Sec-Fetch-Site: cross-site`.
- **Verificación:** `test_csrf_bloquea_origen_ajeno`.

---

## 5. Priorización: qué se corrige primero y por qué

Criterios, en este orden: (1) severidad CVSS; (2) criticidad del activo afectado (Check 1: credenciales y datos
de salud son *alta*); (3) requisito explícito de la guía para el Check 3; (4) facilidad de explotación desde
Internet sin cuenta.

| Orden | Hallazgos | Por qué primero | Criterio de aceptación |
|---|---|---|---|
| 1 | H01 | Crítico (9.1) y sin autenticación previa: permitiría ser administrador. | La app no arranca con configuración insegura (pruebas). |
| 2 | H02, H09 | Altos (7.4); afectan a la identidad. La guía pide expresamente "cierre de sesión real" y "límite de intentos". | Token viejo → 401 tras logout; 6.º intento contra una cuenta → 429 aunque cambie la IP. |
| 3 | H10, H08 | Datos de salud: activo de criticidad alta; se resuelven en el diseño del módulo antes de exponerlo. | 404/403 ante ids ajenos; texto cifrado en la BD (pruebas). |
| 4 | H06 | Requisito explícito de la guía ("protección CSRF si usan cookies"). | 403 ante `Origin` ajeno. |
| 5 | H03, H04 | Privacidad en dispositivos compartidos; esfuerzo bajo. | Sin caché ni borradores tras el logout. |
| 6 | H07, H05 | Requieren acceso local o rol admin; impacto acotado. | CLI sin `--password`; bomba ZIP rechazada. |

---

## 6. Riesgos que quedan abiertos

Se documentan también en `docs/INFORME.md`:

- Sin **MFA** para el administrador (CWE-308).
- El limitador vive en memoria de un solo proceso: con varias instancias haría falta un almacén compartido.
- El bloqueo por cuenta permite a un atacante bloquear una cuenta durante 60 s (contrapartida aceptada de H09).
- Disco efímero en Render gratuito: pérdida de datos en cada despliegue (aceptado con datos ficticios).
- `DATOS_CLAVE` sin rotación automática.
- Auditoría de cambios de programas (repudio R1 del Check 1) solo parcial.

---

## 7. Fuentes

- OWASP, [Top 10:2025](https://owasp.org/Top10/2025/).
- FIRST, [CVSS v3.1: especificación](https://www.first.org/cvss/v3.1/specification-document) y
  [calculadora](https://www.first.org/cvss/calculator/3.1).
- MITRE, [CWE](https://cwe.mitre.org/) (fichas enlazadas en la tabla).
- Consigna del Proyecto Integrador, Check 2; modelo de amenazas en [01-modelo-de-amenazas.md](01-modelo-de-amenazas.md).
