# Check 5 — Pipeline CI/CD seguro

Workflow: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Corre en cada pull request y en cada push a `main`.

```
PR / push ─┬─ backend      ruff + formato + pytest (cobertura)
           ├─ frontend     eslint + tsc + build
           ├─ dependencias pip-audit + npm audit (alto/crítico)
           ├─ secretos     Gitleaks (todo el historial)
           ├─ sast         SonarQube Cloud, espera el Quality Gate  ← necesita backend
           └─ imagen       docker build → Trivy (alto/crítico) → SBOM SPDX
                                   │  solo en push a main
                                   ▼
                    publicar  (entorno production: aprobación manual) → GHCR por digest
                                   ▼
                    desplegar (entorno production) → Render con imgURL=…@sha256:digest
```

## Pasos 1 a 6 de la guía

| Control | Dónde | Cómo se verifica |
|---|---|---|
| Quality Gate que bloquea | job `sast`, `-Dsonar.qualitygate.wait=true` | gate rojo → job rojo → no se publica |
| Gitleaks | job `secretos` (`fetch-depth: 0`) | un secreto en cualquier commit lo hace fallar |
| pip-audit / npm audit | job `dependencias` | falla con CVE conocidas (npm: nivel alto o crítico) |
| Dependabot | [`.github/dependabot.yml`](../.github/dependabot.yml) | PR semanales: uv, npm, Actions, Docker |
| Contenedor sin root + Trivy | [`Dockerfile`](../Dockerfile) (`USER gym`, uid 10001) y job `imagen` | Trivy falla con altas/críticas que tienen arreglo |
| Ruleset en `main` | Settings → Rules | captura en `docs/evidencias/ruleset-main.png` |
| CODEOWNERS | [`.github/CODEOWNERS`](../.github/CODEOWNERS) | el ruleset exige revisión de un propietario |
| Entorno `production` con aprobación | jobs `publicar` y `desplegar` | captura de la aprobación |
| Actions fijadas por SHA | todos los `uses:` con SHA de 40 caracteres + comentario de versión | Dependabot las actualiza |
| SBOM | job `imagen` (Anchore, SPDX JSON) | artefacto `sbom.spdx.json` de la ejecución |
| Mínimo privilegio | `permissions: contents: read` global; `packages: write` solo en `publicar` | |
| Imagen exacta | `imagen` guarda el tar escaneado; `publicar` sube ese mismo tar y pasa el digest a `desplegar` | el digest del resumen coincide con el de Render |

Ningún paso usa `continue-on-error`, `--exit-code 0` ni bypass del ruleset.

## Configuración en GitHub (una vez)

1. **Settings → Collaborators:** añadir a todos los integrantes. Poner sus usuarios en `CODEOWNERS`.
2. **Settings → Secrets and variables → Actions:** secreto `SONAR_TOKEN` (repositorio).
3. **Settings → Environments → `production`:** *Required reviewers* (otro integrante), rama `main` solamente,
   secreto `RENDER_DEPLOY_HOOK` dentro del entorno.
4. **Settings → Code security:** Dependabot alerts y security updates, secret scanning y push protection.
5. **Settings → Rules → New branch ruleset** para `main` (después de la primera ejecución, para que aparezcan los checks):
   - Restrict deletions y Block force pushes.
   - Require a pull request: 1 aprobación, *Require review from Code Owners*, *Dismiss stale approvals*.
   - Require status checks: `Backend (ruff + pytest)`, `Frontend (lint + tipos + build)`,
     `Dependencias vulnerables (pip-audit + npm audit)`, `Secretos (Gitleaks)`,
     `SAST (SonarQube Cloud + Quality Gate)`, `Imagen (build + Trivy + SBOM)`.
   - Bypass list vacía.

## Evidencias

- Ejecución en verde en `main` con `publicar` aprobado: _(enlace)_
- Pull request aprobado por otro integrante: _(enlace)_
- Paquete en GHCR: <https://github.com/PabloPalaciosDev/proy-integracion/pkgs/container/proy-integracion>
- Captura del ruleset: `docs/evidencias/ruleset-main.png`
