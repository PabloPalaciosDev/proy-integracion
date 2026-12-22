# Check 4 — Análisis estático (SonarQube Cloud)

- Proyecto: <https://sonarcloud.io/project/overview?id=PabloPalaciosDev_proy-integracion> (público)
- El job `sast` del pipeline ejecuta el escáner con `-Dsonar.qualitygate.wait=true`: si el Quality Gate no está en verde, el job falla y `publicar` no se ejecuta.
- Cobertura de Python enviada desde `pytest --cov` (`backend/coverage.xml`).

## Triage de Security Hotspots

> Completar tras el primer análisis real. Un renglón por hotspot: estado (corregido / seguro), justificación.

| Hotspot | Archivo | Decisión | Justificación |
|---|---|---|---|
| _(pendiente del primer análisis)_ | | | |

## Hallazgos corregidos (antes → después)

> Sustituir por los 3 hallazgos reales que reporte Sonar. Candidatos ya identificados durante el desarrollo, útiles si Sonar los marca:

1. **Excepción genérica sin manejo (`except Exception` / trazas al cliente).** Antes: un error interno devolvía el traceback de FastAPI. Después: handler global que registra el tipo de error y responde `Error interno del servidor` ([main.py](../backend/app/main.py)).
2. **Dependencias con CVE (`cross-spawn`, crítico, en el árbol de npm).** Antes: `npm audit` reportaba 1 crítica. Después: `npm audit fix` actualizó el lockfile y el pipeline ejecuta `npm audit --omit=dev --audit-level=high`.
3. **Documentación de API pública en producción.** Antes: `/api/docs` y `/api/openapi.json` accesibles en la URL pública. Después: la app no los registra con `COOKIE_SECURE=true`.
