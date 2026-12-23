# Check 5 — Pipeline CI/CD seguro

**Módulo relacionado:** M5 — DevSecOps en el pipeline
**Objetivo (guía):** que ningún cambio llegue a producción sin pasar los controles.

> **Qué pide la guía:** implementar los pasos 1 a 6 de la guía «Del commit a producción»: **Quality Gate que
> bloquea, Gitleaks, pip-audit o npm audit, Dependabot, contenedor sin root escaneado con Trivy, ruleset en
> `main`, CODEOWNERS, entorno `production` con aprobación, Actions fijadas por SHA y SBOM**. Los pull requests
> deben ser aprobados por **otro integrante del equipo**.
> **Evidencias a entregar:** (1) enlace a una ejecución del pipeline **en verde en `main`**, con el job
> `publicar` aprobado; (2) enlace a un pull request aprobado por otro integrante; (3) enlace al paquete en GHCR y
> a `docs/evidencias/` con la captura del ruleset.

Workflow: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Se ejecuta en cada pull request hacia `main`
y en cada push a `main`.

---

## 1. Marco teórico

- **DevSecOps:** integrar los controles de seguridad en el flujo de entrega, de forma automática y obligatoria,
  en vez de revisarlos al final. Un control que se puede saltar no es un control: por eso la guía penaliza
  `continue-on-error`, `--exit-code 0` y los bypass del ruleset.
- **Cadena de suministro (OWASP A03:2025):** el código propio es solo una parte; también hay que confiar en
  dependencias, Actions, imágenes base y en el artefacto que llega a producción. Cada control del pipeline cubre
  un eslabón.
- **Mínimo privilegio en CI:** el `GITHUB_TOKEN` tiene por defecto solo `contents: read`; únicamente `publicar`
  recibe `packages: write`.
- **Inmutabilidad:** se fija todo lo que puede cambiar sin avisar. Las Actions se fijan por SHA (una etiqueta
  como `v4` puede moverse a otro código) y la imagen se despliega por digest (`sha256:…`), no por `latest`.

---

## 2. Flujo

```
Pull request / push a main
 ├─ backend       Backend (ruff + pytest)                       ruff check, ruff format --check, pytest + cobertura
 ├─ frontend      Frontend (lint + tipos + build)                eslint, tsc, vite build
 ├─ dependencias  Dependencias vulnerables (pip-audit + npm audit)
 ├─ secretos      Secretos (Gitleaks)                            todo el historial (fetch-depth: 0)
 ├─ sast          SAST (SonarQube Cloud + Quality Gate)          espera el gate; necesita la cobertura de backend
 └─ imagen        Imagen (build + Trivy + SBOM)                  docker build → Trivy → SBOM SPDX → tar de la imagen
        │  solo en push a main y si TODOS los anteriores pasan
        ▼
   publicar   Publicar en GHCR (requiere aprobación)   entorno production → sube EXACTAMENTE el tar escaneado
        ▼
   desplegar  Desplegar en Render (imagen exacta por digest)   entorno production → deploy hook con imgURL=…@sha256
```

En un pull request solo corren los seis primeros jobs (`publicar` y `desplegar` tienen
`if: github.event_name == 'push' && github.ref == 'refs/heads/main'`).

---

## 3. Cumplimiento de cada elemento de la guía

| Elemento de la guía | Implementación | Cómo bloquea |
|---|---|---|
| **Quality Gate que bloquea** | Job `sast`: `SonarSource/sonarqube-scan-action` con `-Dsonar.qualitygate.wait=true` | Gate rojo → job rojo → `publicar` no corre (`needs`) y el PR no se puede fusionar (check obligatorio en el ruleset). |
| **Gitleaks** | Job `secretos`: `gitleaks/gitleaks-action` con `fetch-depth: 0` (revisa todos los commits) | Cualquier secreto detectado en cualquier commit hace fallar el job. |
| **pip-audit o npm audit** | Job `dependencias`: `pip-audit` sobre `uv export --frozen` (dependencias de producción) y `npm audit --omit=dev --audit-level=high` | Falla con cualquier vulnerabilidad conocida en Python, o alta/crítica en npm. |
| **Dependabot** | [`.github/dependabot.yml`](../.github/dependabot.yml): `uv` (`/backend`), `npm` (`/frontend`), `github-actions` y `docker` (`/`), semanal | Abre PR de actualización, que pasan por el mismo pipeline. |
| **Contenedor sin root escaneado con Trivy** | [`Dockerfile`](../Dockerfile): `useradd --uid 10001 gym` + `USER gym`. Job `imagen`: `aquasecurity/trivy-action` sobre el tar de la imagen, `severity: HIGH,CRITICAL`, `exit-code: "1"`, `ignore-unfixed: true` | Una vulnerabilidad alta o crítica **con arreglo disponible** hace fallar el job. (`ignore-unfixed` no desactiva el control: omite las que aún no tienen parche; es un riesgo abierto documentado en el INFORME.) |
| **Ruleset en `main`** | Settings → Rules (configuración exacta en la guía de configuración, sección 2.5) | Sin PR aprobado y checks en verde no se puede fusionar; sin bypass. |
| **CODEOWNERS** | [`.github/CODEOWNERS`](../.github/CODEOWNERS) | El ruleset exige la revisión de un propietario del código. |
| **Entorno `production` con aprobación** | Jobs `publicar` y `desplegar` con `environment: production`; revisores obligatorios | El job queda en *Waiting* hasta que un revisor lo aprueba. |
| **Actions fijadas por SHA** | Todas las líneas `uses:` llevan el SHA de 40 caracteres y la versión como comentario (p. ej. `actions/checkout@3d3c42e…  # v7.0.1`) | Una etiqueta movida no cambia lo que ejecutamos; Dependabot propone las actualizaciones. |
| **SBOM** | Job `imagen`: `anchore/sbom-action`, formato SPDX JSON, artefacto `sbom.spdx.json` | Inventario de componentes de la imagen, descargable desde la ejecución. |
| **PR aprobado por otro integrante** | Ruleset: 1 aprobación requerida, *Require review from Code Owners*, *Dismiss stale approvals* | GitHub no deja aprobar al autor de su propio PR. |

Otros controles del pipeline: `permissions: contents: read` global; `concurrency` para cancelar ejecuciones
viejas de la misma rama; la imagen se publica con dos etiquetas (`<sha del commit>` y `latest`) y su **digest**
se pasa a `desplegar`.

### 3.1 Versiones fijadas

| Action | Versión | SHA |
|---|---|---|
| actions/checkout | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| actions/setup-node | v7.2.0 | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |
| actions/upload-artifact | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| actions/download-artifact | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |
| astral-sh/setup-uv | v10.4.2 | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| SonarSource/sonarqube-scan-action | v9.0.0 | `df8fcbf68e4d0aa897a60b23717c13dec6bfe079` |
| gitleaks/gitleaks-action | v3.0.0 | `e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e` |
| aquasecurity/trivy-action | v0.36.0 | `ed142fd0673e97e23eac54620cfb913e5ce36c25` |
| anchore/sbom-action | v0.24.4 | `dfcb83b97731532d72be422cbc51ee64adb6fd56` |
| docker/setup-buildx-action | v4.4.1 | `f87e5991a6d7451dcb8d9637bfbc97413f497069` |
| docker/build-push-action | v7.4.0 | `c3c9e263c25d99ce0380d002d59b67737d91b0dc` |
| docker/login-action | v4.8.0 | `8aa5831fb8d48d8f76594c7ddde61ae58019f550` |

Los SHA se obtuvieron de los repositorios oficiales con `git ls-remote` (commit de la etiqueta, *peeled*).

---

## 4. Configuración necesaria en GitHub

Paso a paso en [GUIA_CONFIGURACION_Y_DESPLIEGUE.md](../GUIA_CONFIGURACION_Y_DESPLIEGUE.md), sección 2:
colaboradores, seguridad del repositorio, secretos y variables, entorno `production`, ruleset y notificaciones.

---

### 4.1 Los controles bloquearon el primer PR (#12)

El primer PR (`feat/primera-entrega` → `main`) falló en dos checks obligatorios y el ruleset impidió fusionarlo:

| Check | Qué detectó | Cómo se resolvió (sin desactivar el control) |
|---|---|---|
| `Secretos (Gitleaks)` | Regla `generic-api-key` en `backend/tests/test_controles.py:119` (commit `d0a4b82`): la contraseña **ficticia** de una prueba (`"clave-sin-nombre-1"`) | Revisado por el equipo: no es una credencial de ningún sistema. El test ya no usa un literal con aspecto de contraseña, y se añadió `.gitleaksignore` con la **huella exacta** de ese hallazgo (commit:archivo:regla:línea), no con la regla entera, porque el commit sigue en el historial que Gitleaks revisa. Cualquier otro secreto sigue bloqueando. |
| `SAST (SonarQube Cloud + Quality Gate)` | Vulnerabilidad `pythonsecurity:S6680` (límite de bucle controlado por el usuario) → calificación de seguridad D | Corregido en el código: ver `docs/04-sast.md`, hallazgo 1. |

**📸 CAPTURA:** `docs/evidencias/05-pr-bloqueado.png`: el PR #12 con los dos checks en rojo y *Merging is
blocked*. Sirve como la captura de "PR bloqueado por un check en rojo".

## 5. Evidencias

| # | Evidencia (guía) | Enlace / archivo |
|---|---|---|
| 1 | Ejecución del pipeline **en verde en `main`** con `publicar` **aprobado** | ✍️ `https://github.com/PabloPalaciosDev/proy-integracion/actions/runs/<id>` |
| 2 | Pull request aprobado por otro integrante | ✍️ `https://github.com/PabloPalaciosDev/proy-integracion/pull/<n>` |
| 3a | Paquete en GHCR | <https://github.com/PabloPalaciosDev/proy-integracion/pkgs/container/proy-integracion> |
| 3b | **📸 CAPTURA** del ruleset de `main` | `docs/evidencias/05-ruleset-main.png` |

Capturas complementarias recomendadas:

| Captura | Archivo |
|---|---|
| Resumen de la ejecución con los 8 jobs en verde | `docs/evidencias/05-pipeline-verde.png` |
| Pantalla de aprobación del entorno `production` (*Review deployments*) | `docs/evidencias/05-aprobacion-production.png` |
| PR con la revisión aprobada de otro integrante y los checks en verde | `docs/evidencias/05-pr-aprobado.png` |
| Configuración del entorno `production` (revisores, rama `main`) | `docs/evidencias/05-entorno-production.png` |
| Un PR bloqueado por un check en rojo (demuestra que el control bloquea) | `docs/evidencias/05-pr-bloqueado.png` |
| Artefacto `sbom.spdx.json` en la ejecución | `docs/evidencias/05-sbom.png` |
