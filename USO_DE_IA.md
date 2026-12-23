# Uso de IA

Declaración exigida por la sección C.5 de la guía del proyecto: herramientas usadas, para qué tareas, prompts
representativos y qué tuvimos que corregir de lo que generó el agente.

## 1. Herramientas

| Herramienta | Modelo | Quién la usó | Para qué |
|---|---|---|---|
| **Claude Code** (extensión de VS Code) | Claude Opus | ✍️ integrante | Código, pruebas, workflows y borradores de la documentación (sección 2) |
| ✍️ (otras herramientas del equipo, p. ej. la usada para la *Guía de defensa*) | ✍️ | ✍️ | ✍️ |

## 2. Tareas en las que se usó

**Código**

- **Módulo de salud:** modelos, router, cifrado Fernet de los textos, validación de rangos, auditoría de las
  lecturas del admin, pantalla en React y pruebas.
- **Correcciones de los hallazgos del Check 2:**
  - H01: *fail secure* con `ENTORNO`.
  - H02: logout real con versión de sesión.
  - H03/H04: limpieza de datos locales al cerrar sesión.
  - H05: límites anti bomba ZIP.
  - H07: CLI sin contraseña en argumentos.
  - H09: límite de intentos por cuenta.
- **Controles transversales:**
  - CSRF por `Origin`, cabeceras y CSP, eventos de seguridad, manejador global de errores;
  - `/health` y usuarios iniciales por variables de entorno (Render gratuito no tiene Shell).

**Pipeline y despliegue**

- Workflows de GitHub Actions: CI, SonarQube, Gitleaks, pip-audit/npm audit, Trivy, SBOM, publicación en GHCR,
  despliegue en Render y monitoreo.
- Dependabot y CODEOWNERS.
- Imagen única (API + PWA) y servidor de estáticos.

**Documentación** (borradores, revisados por el equipo)

- `docs/01` a `docs/07`, `INFORME.md` y el DFD (SVG/PNG).
- Guía de configuración, guiones de la defensa y `SEGURIDAD.md`.
- Cálculo y verificación de los puntajes CVSS con la fórmula oficial.

## 3. Prompts representativos

1. «Agrega a la app datos de salud (peso, sueño, agua, lesiones…) con control de acceso por objeto, validación de
   rangos y cifrado de los textos sensibles; el admin solo puede leer y cada lectura debe quedar auditada sin
   datos sensibles. Escribe pruebas que demuestren que un usuario no puede leer ni borrar registros de otro
   cambiando un id.»
2. «Crea un pipeline con Quality Gate bloqueante, Gitleaks, pip-audit/npm audit, Trivy sobre la imagen exacta que
   luego se publica, SBOM, entorno `production` con aprobación, despliegue en Render por digest y acciones fijadas
   por SHA. Nada de `continue-on-error` ni `--exit-code 0`.»
3. «Corrige los hallazgos del Check 2 empezando por H01 (9.1): la app no debe poder arrancar en producción con la
   clave por defecto ni sin cookie `Secure`, y el logout debe invalidar el token en el servidor. Añade una prueba
   por cada corrección y verifica los vectores CVSS con la fórmula oficial.»

## 4. Qué tuvimos que corregir o verificar

| # | Qué generó o hizo el agente | Problema | Corrección |
|---|---|---|---|
| 1 | SHA de las GitHub Actions | En dos acciones tomó el SHA del **objeto de etiqueta**, que no sirve en `uses:` | Se resolvieron contra los repositorios oficiales con `git ls-remote` (etiqueta *peeled*) |
| 2 | Nuevas dependencias (`cryptography`, `pytest-cov`, `pip-audit`) | Riesgo de *slopsquatting* (regla C.3) | Se comprobó que cada una existe en PyPI, es la oficial y está mantenida, antes de añadirla |
| 3 | `npm audit` | Una vulnerabilidad crítica (`cross-spawn`) en el árbol de dependencias | `npm audit fix` y nuevo análisis |
| 4 | CSP en la app | La puso también en desarrollo, lo que rompía `/api/docs` | Se limitó a `COOKIE_SECURE=true` |
| 5 | Deploy hook de Render | Pasaba el digest **sin codificar** en la URL | `curl --data-urlencode` |
| 6 | Manejador global de errores | Llamaba al registro de eventos con un parámetro `tipo` que chocaba con el primer argumento: la llamada lanzaba `TypeError` y **el propio manejador fallaba**. Ninguna prueba unitaria lo detectó; apareció al probar el arranque completo | Primer parámetro solo posicional (`tipo, /`) y prueba `test_error_inesperado_responde_500_generico` |
| 7 | Prueba de H01 | La prueba existente validaba el comportamiento **vulnerable** (arrancar con `COOKIE_SECURE=false`) | Se reescribió para exigir el comportamiento seguro |
| 8 | Prueba de extremo a extremo | Usó una BD `:memory:` que se recreaba en cada conexión ("no such table"), lo que daba un falso fallo | BD en archivo temporal |
| 9 | Límite de intentos solo por IP | Detrás del proxy, uvicorn toma la IP del `X-Forwarded-For`, que el cliente puede falsificar (comprobado en el código de uvicorn) | Segundo límite **por cuenta** (H09) y tope de memoria del limitador |
| 10 | Enlaces permanentes de `docs/03-controles.md` | Quedaban desfasados tras cambiar el código | Se regeneraron buscando anclas en el código, no números de línea a mano |
| 11 | Puntajes CVSS | Debían comprobarse, no copiarse | Recalculados con la fórmula oficial de CVSS 3.1: los 7 del equipo eran correctos; se añadieron H08–H10 |
| 12 | Afirmaciones de la documentación | Algunos borradores afirmaban cosas no verificables: cifrado de disco de Render, mitigación DDoS, una prueba de propiedad de sesiones que no existía | Se eliminaron o matizaron. Para la propiedad de sesiones se **añadió la prueba** (`test_no_se_puede_tocar_la_sesion_de_otro_usuario`) |
| 13 | Valores del equipo | URL de Render, hallazgos reales de SonarQube, integrantes, resultados del simulacro | El agente dejó marcadores ✍️ en lugar de inventarlos |

## 5. Cómo aplicamos las reglas de la sección C

| Regla | Cómo se cumplió |
|---|---|
| **C.1 — El equipo responde por cada línea** | Todo cambio entra por PR revisado por otro integrante (ruleset + CODEOWNERS). Los guiones de la defensa incluyen preguntas y respuestas sobre el código. |
| **C.2 — Nada sensible en el chat** | No se pegaron secretos, tokens, `.env` ni datos personales. El agente no leyó ni modificó `backend/.env`. Los secretos de producción se generan en local y van directo a Render. Solo datos ficticios. |
| **C.3 — Verificar dependencias** | Sección 4, fila 2. Además, pip-audit, npm audit, Dependabot y Trivy en el pipeline. |
| **C.4 — Sin excepciones en los controles** | El código generado pasa por el mismo SonarQube, pipeline y revisión. Ningún control se desactivó para que algo pasara. |
| **C.5 — Declararlo** | Este archivo. |

**Lección principal:** pedir la seguridad **de forma explícita y con una prueba que la demuestre** funcionó
mucho mejor que pedir "hazlo seguro". Aun así, hubo que revisar todo: dos de los errores más relevantes
(filas 6 y 7) estaban en código o pruebas que parecían correctos.
