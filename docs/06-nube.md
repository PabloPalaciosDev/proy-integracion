# Check 6 — Despliegue seguro en la nube (Render)

**Módulo relacionado:** M6 — Responsabilidad compartida
**Objetivo (guía):** publicar la aplicación con una URL pública, entendiendo qué protege el proveedor y qué
protege el equipo.

> **Qué pide la guía:** desplegar en Render siguiendo el paso 7 (el pipeline despliega **la imagen exacta
> aprobada**); configuración segura: **solo HTTPS, modo debug apagado, secretos como variables de entorno de
> Render**; escribir la **matriz de responsabilidad compartida**: qué asegura Render y qué asegura el equipo
> (sistema operativo, red, TLS, imagen, código, datos, identidades, secretos).
> **Evidencias a entregar:** (1) URL pública (`https://…onrender.com`); (2) enlace a la ejecución del pipeline
> que hizo el despliegue; (3) enlace a este documento.
> **Recuerda (guía):** la URL debe seguir funcionando hasta recibir la nota; el plan gratuito tarda unos
> segundos en despertar y no es un error.

---

## 1. Marco teórico: responsabilidad compartida

En la nube, la seguridad se reparte. El proveedor asegura **la nube** (centros de datos, hardware, hipervisor,
red física, sistema operativo de los hosts, plataforma de ejecución). El cliente asegura **lo que pone en la
nube** (su código, su imagen, sus datos, sus identidades, sus secretos y la configuración que elige). En una
plataforma como servicio (PaaS) como Render, el proveedor asume más capas que en IaaS, pero un fallo del código o
un secreto filtrado sigue siendo responsabilidad del equipo: *usar la nube no traslada las vulnerabilidades de
la aplicación al proveedor*.

---

## 2. Arquitectura desplegada

- **Imagen única** ([`Dockerfile`](../Dockerfile)): etapa Node que compila la PWA y etapa `python:3.12-slim`
  que instala las dependencias con `uv sync --frozen --no-dev`, copia la app y la PWA, y corre como `gym`
  (uid 10001, sin root). FastAPI sirve `/api`, `/health` y la PWA desde el **mismo origen**, de modo que la
  cookie `SameSite=Lax` funciona sin CORS entre dominios.
- **Servicio de Render:** *Web Service* desde imagen existente (`ghcr.io/pablopalaciosdev/proy-integracion`),
  plan gratuito, *Auto-Deploy* apagado. Render fija `$PORT` y termina TLS.
- **Despliegue (paso 7):** el job `desplegar` llama al *deploy hook* de Render con
  `imgURL=ghcr.io/pablopalaciosdev/proy-integracion@sha256:<digest>`. El digest es el de la imagen que pasó
  Trivy y que se aprobó en el entorno `production`. Render descarga **esa** imagen, no `latest`.

## 3. Configuración segura

| Requisito de la guía | Cómo se cumple | Cómo se verifica |
|---|---|---|
| **Solo HTTPS** | Render sirve en HTTPS y redirige HTTP→HTTPS. La app envía `Strict-Transport-Security` y la cookie lleva `Secure`. Con `ENTORNO=produccion` la app no arranca si `COOKIE_SECURE` no es `true`. | `curl -I http://<servicio>.onrender.com` → redirección 301/308 a https; cabecera `strict-transport-security` en `/health`. |
| **Modo debug apagado** | Uvicorn sin `--reload`; `ENTORNO=produccion` apaga `/api/docs` y `/api/openapi.json`; los errores responden 500 genérico sin traza. | `/api/docs` → 404; el workflow Monitoreo lo comprueba cada 30 min. |
| **Secretos como variables de entorno de Render** | `SECRET_KEY`, `DATOS_CLAVE`, `ADMIN_PASSWORD` y `ATLETA_PASSWORD` solo en *Environment* de Render. Ninguno en el repositorio (Gitleaks lo vigila). | Captura de la pantalla *Environment* con los valores ocultos. |

### 3.1 Variables de entorno del servicio

| Variable | Valor | Secreto |
|---|---|---|
| `ENTORNO` | `produccion` | No |
| `SECRET_KEY` | Aleatoria de ≥ 32 caracteres | **Sí** |
| `DATOS_CLAVE` | Clave Fernet | **Sí** |
| `COOKIE_SECURE` | `true` | No |
| `DOMAIN` | `<servicio>.onrender.com` | No |
| `ZONA_HORARIA` | `America/Panama` | No |
| `JWT_EXPIRA_MINUTOS` | `1440` (24 h para la demo) | No |
| `ADMIN_USUARIO` / `ADMIN_PASSWORD` | Usuario ficticio / contraseña de ≥ 12 caracteres | **Sí** (contraseña) |
| `ATLETA_USUARIO` / `ATLETA_PASSWORD` | Usuario ficticio / contraseña de ≥ 12 caracteres | **Sí** (contraseña) |

`PORT` no se define: lo fija Render. Pasos detallados en
[GUIA_CONFIGURACION_Y_DESPLIEGUE.md](../GUIA_CONFIGURACION_Y_DESPLIEGUE.md), sección 4.

**¿Por qué usuarios iniciales por variables de entorno?** El plan gratuito de Render no ofrece *Shell* para
ejecutar la CLI y su disco es efímero: la base de datos empieza vacía en cada despliegue. Al arrancar, la app crea
esos dos usuarios si no existen (Argon2id, nunca los sobrescribe, nunca registra la contraseña) y **no arranca**
si una contraseña tiene menos de 12 caracteres.

---

## 4. Matriz de responsabilidad compartida

| Capa (guía) | Qué asegura **Render** | Qué asegura **el equipo** |
|---|---|---|
| **Sistema operativo** | SO de los hosts, parches del kernel, runtime de contenedores, aislamiento entre clientes. | El SO **dentro de la imagen**: base `python:3.12-slim`, actualizada por Dependabot (`docker`) y escaneada por Trivy; sin paquetes innecesarios; proceso sin root. |
| **Red** | Red física y del centro de datos, balanceador y proxy de borde, las protecciones de red que ofrezca la plataforma, aislamiento de la red interna del servicio. | Lo que la app acepta: rate limit por IP y por cuenta, validación de `Origin` (CSRF), CORS restringido a su dominio, sin puertos extra (solo `$PORT`). |
| **TLS** | Emisión y renovación automática del certificado de `*.onrender.com`; terminación TLS; redirección HTTP→HTTPS. | Exigir HTTPS en la app: cookie `Secure`, HSTS, CSP que solo permite recursos del propio origen (`'self'`); no arrancar con `COOKIE_SECURE=false` en producción. |
| **Imagen** | Descargar y ejecutar la imagen indicada por digest; reiniciarla si cae (health check). | Construirla (Dockerfile multi-etapa), escanearla (Trivy), inventariarla (SBOM), aprobarla (`production`) y desplegarla **por digest**; usuario sin root. |
| **Código** | — (Render no revisa el código). | Revisión por PR aprobada por otro integrante, SonarQube con Quality Gate, 141 pruebas, controles del Check 3. |
| **Datos** | Almacenamiento subyacente del servicio (efímero en el plan gratuito) y su protección física. | Qué se guarda y cómo: cifrado de los textos de salud (`DATOS_CLAVE`), control de acceso por objeto, solo datos ficticios, decisión sobre persistencia y copias (riesgo aceptado en el plan gratuito). |
| **Identidades** | Autenticación de las cuentas de Render (con MFA si el equipo la activa) y sus permisos. | Usuarios de la app (Argon2id, roles, sesiones revocables); MFA en GitHub, Render y SonarQube; quién puede aprobar en `production`; colaboradores mínimos. |
| **Secretos** | Almacenar cifradas las variables de entorno y entregarlas al contenedor. | Generarlos con calidad (aleatorios, longitud), no publicarlos (Gitleaks, push protection), no registrarlos en logs, rotarlos si se filtran. |
| *Disponibilidad* | Plataforma, reinicio automático, *health check*. | Endpoint `/health`, workflow Monitoreo con alertas por correo; aceptar el "despertar" del plan gratuito. |
| *Registro* | Captura de stdout del contenedor en *Logs*. | Emitir eventos de seguridad útiles y sin datos sensibles; revisarlos (Check 7). |

---

## 5. Limitaciones conocidas (plan gratuito)

- **Disco efímero:** la SQLite se reinicia con cada despliegue o reinicio. Aceptable con datos ficticios para
  la demostración; los usuarios iniciales se recrean solos. En producción real: disco persistente de Render o
  PostgreSQL gestionado, con copias.
- **Suspensión por inactividad:** tras unos minutos sin tráfico el servicio se duerme; la primera petición tarda
  unos segundos (la guía lo advierte: no es un error). El monitoreo reintenta hasta 5 veces.
- **Sin Shell:** por eso los usuarios iniciales se crean desde variables de entorno.

---

## 6. Evidencias

| # | Evidencia (guía) | Enlace / archivo |
|---|---|---|
| 1 | URL pública | ✍️ `https://<servicio>.onrender.com` |
| 2 | Ejecución del pipeline que hizo el despliegue (job `desplegar` en verde) | ✍️ `https://github.com/PabloPalaciosDev/proy-integracion/actions/runs/<id>` |
| 3 | Este documento | `docs/06-nube.md` |

| 📸 Captura | Archivo |
|---|---|
| Servicio de Render mostrando la imagen desplegada con su digest | `docs/evidencias/06-render-imagen-digest.png` |
| Pantalla *Environment* de Render con los secretos **ocultos** | `docs/evidencias/06-render-variables.png` |
| Resumen del job `desplegar` con el digest | `docs/evidencias/06-job-desplegar.png` |
| Navegador en la URL pública con el candado HTTPS | `docs/evidencias/06-https.png` |
| `/api/docs` devolviendo 404 en producción | `docs/evidencias/06-docs-404.png` |
