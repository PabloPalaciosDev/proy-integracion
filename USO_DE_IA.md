# Uso de IA

## Herramientas
- **Claude Code** (modelo Claude, en VS Code): desarrollo de la funcionalidad de salud, endurecimiento, pruebas, borradores del pipeline y de la documentación.

## Tareas
- Módulo de salud (modelos, router, cifrado de campos, pruebas, pantalla en React).
- Controles: Origin/CSRF, cabeceras, registro de eventos de seguridad, handler de errores.
- Workflows de GitHub Actions (CI, Trivy, SBOM, publicación, monitoreo), Dependabot, CODEOWNERS.
- Imagen única (API + PWA) para Render y servidor de estáticos seguro.
- Borradores de `docs/03…07` e `INFORME.md`.

## Prompts representativos
1. «Agrega a la app datos de salud (peso, sueño, agua, lesiones…) con control de acceso por objeto, validación de rangos y cifrado de los textos sensibles; el admin solo puede leer y cada lectura debe quedar auditada sin datos sensibles.»
2. «Crea un pipeline con Quality Gate bloqueante, Gitleaks, pip-audit/npm audit, Trivy sobre la imagen exacta que luego se publica, SBOM, entorno `production` con aprobación y acciones fijadas por SHA.»
3. «Escribe pruebas que demuestren que un usuario no puede leer ni borrar registros de otro cambiando un id y que la fuerza bruta se registra y se detiene.»

## Qué hubo que corregir / verificar
- Los SHA de las acciones se resolvieron contra los repositorios oficiales con `git ls-remote` (etiqueta *peeled*): el primer intento tomó el SHA del objeto de etiqueta en dos acciones, que no sirve para `uses:`.
- Se verificó que `cryptography` (PyCA) es el paquete oficial y mantenido antes de añadirlo; `pytest-cov` y `pip-audit` igual.
- `npm audit` reportaba una vulnerabilidad crítica (`cross-spawn`); se corrigió con `npm audit fix`.
- Las URL de SonarQube, el `CODEOWNERS` y el despliegue en Render requieren valores reales del equipo; el agente dejó marcadores en lugar de inventarlos.
- Al añadir la CSP en la app, el agente la puso también en desarrollo, lo que habría roto `/api/docs`; se limitó a `COOKIE_SECURE=true`.
- Los números de línea de `docs/03-controles.md` quedaron desfasados tras un cambio en `main.py`; se regeneraron desde anclas del código.
- El deploy hook de Render recibía el digest sin codificar en la URL; se pasó a `--data-urlencode`.
- Todo el código fue revisado por el equipo y pasa por el mismo SAST, pipeline y revisión de PR.
