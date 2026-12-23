# Check 4 — Análisis estático (SAST) con SonarQube Cloud

**Módulo relacionado:** M4 — SonarQube
**Objetivo (guía):** encontrar y corregir defectos de seguridad en el código antes de desplegar.

> **Qué pide la guía:** conectar el repositorio a SonarQube Cloud con el proyecto **público**; dejar el
> **Quality Gate en verde**; revisar **todos los Security Hotspots** (corregidos o marcados como seguros, siempre
> con justificación); documentar **al menos 3 hallazgos corregidos con el antes y el después**.
> **Evidencias a entregar:** (1) enlace al proyecto en SonarQube Cloud; (2) enlace a este documento con el triage
> y los 3 hallazgos corregidos.

> ⚠️ **Este documento se completa con los resultados reales del análisis.** Las secciones marcadas con
> **📸 CAPTURA** o **✍️ COMPLETAR** dependen de lo que reporte SonarQube; no se rellenan con supuestos.

---

## 1. Marco teórico

### 1.1 ¿Qué es SAST?
El análisis estático de seguridad (*Static Application Security Testing*) examina el **código fuente sin
ejecutarlo**: recorre el árbol sintáctico y el flujo de datos para detectar patrones peligrosos (entradas que
llegan a una consulta, secretos en el código, criptografía débil, excepciones mal manejadas). Encuentra defectos
temprano, cuando corregirlos es barato, pero puede dar falsos positivos y no ve la configuración en ejecución; por
eso se complementa con pruebas (Check 3), análisis de dependencias e imagen (Check 5) y monitoreo (Check 7).

### 1.2 Conceptos de SonarQube
| Concepto | Significado |
|---|---|
| **Issue** | Problema confirmado por una regla. Se clasifica por la cualidad afectada: *Security* (vulnerabilidad), *Reliability* (bug) y *Maintainability* (code smell), con severidad. |
| **Security Hotspot** | Código **sensible** para la seguridad que necesita revisión humana: no es necesariamente una vulnerabilidad. Se marca como *Fixed* (se corrigió) o *Safe* (es seguro, con justificación). |
| **Quality Gate** | Conjunto de condiciones (sobre el **código nuevo**) que el análisis debe cumplir: p. ej. sin issues nuevos de cierta severidad, hotspots revisados, cobertura mínima y duplicación máxima. Si falla, el análisis falla. |
| **Código nuevo** | Lo cambiado desde la referencia configurada (*New Code definition*). El gate se evalúa sobre él para no castigar deuda antigua. |
| **Cobertura** | Porcentaje de líneas ejecutadas por las pruebas, que SonarQube lee de `backend/coverage.xml`. |

### 1.3 Cómo bloquea el pipeline
El job `SAST (SonarQube Cloud + Quality Gate)` de [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
ejecuta el escáner con `-Dsonar.qualitygate.wait=true`: espera el resultado del gate y **falla si no está en
verde**. `publicar` depende de este job (`needs`), así que un gate rojo impide publicar y desplegar. Además el
ruleset de `main` exige este check para fusionar un pull request.

---

## 2. Configuración del proyecto

| Elemento | Valor |
|---|---|
| Proyecto en SonarQube Cloud | ✍️ COMPLETAR: `https://sonarcloud.io/project/overview?id=<projectKey>` |
| Visibilidad | Público (requisito de la guía) |
| Organización / clave | Las de [`sonar-project.properties`](../sonar-project.properties) (`sonar.organization`, `sonar.projectKey`); deben coincidir con las de SonarQube Cloud |
| Método de análisis | **CI-based** (GitHub Actions). El *Automatic Analysis* debe estar desactivado, o el escáner del pipeline falla. |
| Fuentes | `backend/app`, `frontend/src` |
| Pruebas | `backend/tests` |
| Cobertura | `backend/coverage.xml`, generado por `pytest --cov=app --cov-report=xml` en el job `backend` |
| Exclusiones de cobertura | `frontend/src/**` (el frontend no tiene pruebas unitarias; sí pasa lint, typecheck y build) y `backend/app/cli.py` (herramienta interactiva de consola). El código sigue analizándose; solo se excluye del cálculo de cobertura. |
| Token | `SONAR_TOKEN` como secreto del repositorio en GitHub; nunca en el código |

Pasos detallados de creación: [GUIA_CONFIGURACION_Y_DESPLIEGUE.md](../GUIA_CONFIGURACION_Y_DESPLIEGUE.md), sección 3.

### 2.1 Condiciones del Quality Gate
✍️ COMPLETAR copiando las condiciones del gate asignado al proyecto (SonarQube Cloud → proyecto →
*Project Settings → Quality Gate*):

| Métrica (código nuevo) | Operador | Valor |
|---|---|---|
| ✍️ | | |
| ✍️ | | |

**📸 CAPTURA:** `docs/evidencias/04-quality-gate.png`: vista *Overview* del proyecto con el Quality Gate en
verde (*Passed*).

---

## 3. Triage de Security Hotspots

Regla del equipo: **ningún hotspot queda en *To review***. Cada uno se corrige (*Fixed*) o se marca como
seguro (*Safe*) con la justificación escrita en SonarQube **y** copiada aquí.

| # | Regla / categoría | Archivo:línea | Decisión (Fixed / Safe) | Justificación |
|---|---|---|---|---|
| 1 | ✍️ | | | |
| 2 | ✍️ | | | |

Justificaciones que el equipo ya puede sustentar si SonarQube marca estos puntos (comprobarlas contra el hotspot
real antes de usarlas):

| Posible hotspot | Justificación técnica |
|---|---|
| Uso de criptografía / generación de claves (`cifrado.py`) | Se usa Fernet (AES-128-CBC + HMAC-SHA256) de la librería `cryptography` (PyCA); la clave sale de `DATOS_CLAVE` o se deriva con HKDF-SHA256 de `SECRET_KEY`; no se implementa criptografía propia. |
| Configuración de CORS (`main.py`) | `allow_origins` es una lista explícita construida desde `DOMAIN` (sin `*`), con credenciales solo para ese origen. |
| Cookie sin flags (`auth.py`) | La cookie se crea con `httponly=True`, `secure=settings.cookie_secure` (obligatoriamente `true` en producción, ver `validar_produccion`) y `samesite="lax"`. |
| Escucha en `0.0.0.0` (`Dockerfile`) | Necesario dentro del contenedor; Render solo expone el puerto a través de su proxy HTTPS. |
| Contraseñas en código de pruebas (`tests/`) | Datos ficticios de prueba, solo en tests; no son credenciales reales. |
| Expresiones regulares (`importador.py`) | Los tres patrones (`[^a-z0-9]+`, `(\d+)\s*(?:(?:-\|–\|a\|/)\s*(\d+))?` y `(\d+):(\d{1,2})`) no tienen cuantificadores anidados ni alternativas que se solapen, así que no hay retroceso catastrófico (ReDoS); se aplican a celdas de un archivo de 2 MB como máximo. |

**📸 CAPTURA:** `docs/evidencias/04-hotspots.png`: pestaña *Security Hotspots* con 100 % revisados.

---

## 4. Hallazgos corregidos (antes → después)

La guía pide **al menos 3 hallazgos reales de SonarQube**, con el antes y el después. Por cada uno: regla y
severidad, enlace al issue, fragmento de código antes, fragmento después, enlace al commit o PR de la corrección
y captura del issue cerrado.

### Hallazgo 1 — ✍️ COMPLETAR (regla, severidad)
- **Issue en SonarQube:** ✍️ enlace
- **Antes:**
  ```python
  # ✍️ fragmento original
  ```
- **Después:**
  ```python
  # ✍️ fragmento corregido
  ```
- **Por qué era un problema / qué se hizo:** ✍️
- **Commit / PR:** ✍️ enlace
- **📸 CAPTURA:** `docs/evidencias/04-hallazgo-1.png`

### Hallazgo 2 — ✍️ COMPLETAR
(misma estructura)

### Hallazgo 3 — ✍️ COMPLETAR
(misma estructura)

### Procedimiento para obtenerlos
1. Tras el primer análisis, abrir *Issues* filtrando por *Software quality: Security* y por *Reliability*.
2. Elegir tres (preferentemente de seguridad), corregirlos en una rama y abrir un PR.
3. El PR muestra el análisis de SonarQube sobre el código nuevo; tras fusionar, el issue pasa a *Closed/Fixed*.
4. Capturar el issue cerrado y copiar aquí el antes y el después.

> **Si SonarQube no reporta 3 issues:** documentarlo así, con captura, y presentar como hallazgos corregidos los
> que el análisis estático del equipo encontró durante el desarrollo (Check 2: H01–H07, con su antes y después en
> los commits), indicando claramente que **no** provienen de SonarQube. No se debe presentar como hallazgo de
> SonarQube algo que la herramienta no reportó.

---

## 5. Evidencias que requieren captura

| Captura | Archivo |
|---|---|
| Quality Gate en verde | `docs/evidencias/04-quality-gate.png` |
| Hotspots 100 % revisados | `docs/evidencias/04-hotspots.png` |
| Cada hallazgo corregido (issue cerrado) | `docs/evidencias/04-hallazgo-1.png`, `-2.png`, `-3.png` |
| Job `SAST` en verde en GitHub Actions | `docs/evidencias/04-job-sast.png` |
