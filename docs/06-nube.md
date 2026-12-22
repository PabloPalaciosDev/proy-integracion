# Check 6 — Despliegue seguro en la nube (Render)

- **URL pública:** _(pendiente: https://…onrender.com)_
- **Ejecución del pipeline que desplegó:** _(enlace)_
- **Imagen:** una sola ([`Dockerfile`](../Dockerfile)). Compila la PWA con Node y la sirve junto con la API desde
  FastAPI, en el mismo origen, así la cookie `SameSite=Lax` funciona sin CORS. Corre como usuario sin root (uid 10001).
- **Despliegue:** el job `desplegar` llama al *deploy hook* de Render con `imgURL=ghcr.io/pablopalaciosdev/proy-integracion@sha256:<digest>`:
  Render ejecuta **el digest exacto** que pasó Trivy y que se aprobó en el entorno `production`. El auto-deploy de Render está apagado.
- **Configuración segura:**
  - Solo HTTPS: Render termina TLS y redirige HTTP→HTTPS; la app añade HSTS y la cookie `Secure`.
  - Modo debug apagado: uvicorn sin `--reload`, `COOKIE_SECURE=true` (apaga `/api/docs` y `/api/openapi.json`), errores sin traza.
  - Secretos (`SECRET_KEY`, `DATOS_CLAVE`) solo como variables de entorno de Render; la app no arranca con una `SECRET_KEY` débil.

## Puesta en marcha en Render (una vez)

1. Tras el primer `publicar`, en GitHub → *Packages* → `proy-integracion` → *Package settings* → **Change visibility: Public**
   (o registra credenciales de GHCR en Render).
2. Render → *New* → **Web Service** → *Existing image* → `ghcr.io/pablopalaciosdev/proy-integracion:latest`. Plan gratuito.
3. *Environment*:

   | Variable | Valor |
   |---|---|
   | `SECRET_KEY` | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `DATOS_CLAVE` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
   | `COOKIE_SECURE` | `true` |
   | `DOMAIN` | `<servicio>.onrender.com` |
   | `ZONA_HORARIA` | `America/Panama` |

   No definas `PORT`: lo fija Render.
4. *Settings*: Health Check Path `/api/health`; **Auto-Deploy: Off**.
5. *Settings → Deploy Hook*: copia la URL a GitHub como secreto `RENDER_DEPLOY_HOOK` del entorno `production`.
   La URL pública va en la variable de repositorio `URL_PUBLICA` (la usa el workflow Monitoreo).
6. Usuarios de demo (ficticios), en Render → *Shell*:
   `python -m app.cli crear-usuario --nombre admin --rol admin` y `python -m app.cli crear-usuario --nombre ana --rol atleta`.

## Matriz de responsabilidad compartida

| Capa | Render (proveedor) | Equipo |
|---|---|---|
| Centro de datos, hardware, hipervisor | ✅ | — |
| Sistema operativo del host y runtime de contenedores | ✅ parches y aislamiento | — |
| Red: perímetro, balanceador, DDoS básico | ✅ | Límite de intentos y validación de `Origin` en la app |
| TLS y certificados | ✅ emite, renueva y termina TLS | Cookie `Secure`, HSTS, ningún enlace http |
| Imagen de contenedor | Ejecuta la imagen indicada | ✅ base `python:3.12-slim`, usuario sin root, Trivy, SBOM, despliegue por digest |
| Código de la aplicación | — | ✅ revisión en PR, SonarQube, tests de seguridad |
| Dependencias | — | ✅ pip-audit, npm audit, Dependabot |
| Datos | Almacenamiento del servicio | ✅ cifrado de los campos de salud, solo datos ficticios |
| Identidades y acceso | Cuentas de Render (MFA de los integrantes) | ✅ roles de la app, Argon2id, sesiones; MFA en GitHub; revisores de `production` |
| Secretos | Almacena las variables de entorno | ✅ qué se guarda, generación, rotación; nunca en el repo (Gitleaks, push protection) |
| Logs y monitoreo | Logs de la plataforma | ✅ eventos de seguridad en JSON, workflow Monitoreo con alertas por correo |

## Limitaciones conocidas

- El disco del plan gratuito es **efímero**: la SQLite se reinicia con cada despliegue o reinicio. Aceptable con datos
  ficticios; en producción real se usaría un disco persistente de Render o PostgreSQL gestionado.
- El plan gratuito se duerme tras unos minutos sin tráfico: la primera petición tarda unos segundos.
