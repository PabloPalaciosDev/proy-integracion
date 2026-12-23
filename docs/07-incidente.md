# Check 7 — Monitoreo y respuesta a incidentes

**Módulo relacionado:** M7 — Logs y detección de anomalías
**Objetivo (guía):** darse cuenta de un ataque y responder a tiempo.

> **Qué pide la guía:** implementar el paso 8: **`/health`, cabeceras de seguridad, registro de eventos de
> seguridad sin datos sensibles, `monitoreo.yml` y alertas por correo**; **simular un incidente** contra la propia
> aplicación (por ejemplo, fuerza bruta al inicio de sesión), que debe quedar registrado en los logs y ser
> detenido por el control (límite de intentos); escribir un **informe de incidente** breve: línea de tiempo, cómo
> se detectó, cómo se contuvo, qué evidencia hay en los logs y qué se mejoraría.
> **Evidencias a entregar:** (1) enlace a una ejecución del workflow **Monitoreo** en verde; (2) enlace a este
> documento con el informe y la captura de los logs.
> **Regla B de la guía:** ninguna prueba de ataque fuera de la propia aplicación.

---

## 1. Marco teórico

- **Monitoreo:** observar de forma continua que el servicio está disponible y mantiene su configuración segura
  (sondeo externo, como haría un usuario).
- **Registro de eventos de seguridad:** dejar rastro estructurado (JSON) de lo que importa para detectar e
  investigar: autenticaciones, bloqueos, accesos denegados y accesos a datos sensibles. **Nunca** se registran
  contraseñas, tokens, cookies ni contenido sensible (OWASP A09:2025; CWE-532).
- **Detección de anomalías:** un patrón fuera de lo normal (muchos `login.fallido` seguidos desde una IP o contra
  una cuenta) indica un ataque.
- **Respuesta a incidentes:** preparación → detección y análisis → contención → erradicación y recuperación →
  lecciones aprendidas. El informe de la sección 5 sigue ese orden.

---

## 2. Implementación del paso 8

| Elemento (guía) | Implementación | Ubicación |
|---|---|---|
| **`/health`** | `GET /health` (y su alias `GET /api/health`) responde `{"estado":"ok"}` sin datos internos (ni versión ni configuración). Lo usan el *health check* de Render, el `HEALTHCHECK` de la imagen y el workflow Monitoreo. | `backend/app/main.py` |
| **Cabeceras de seguridad** | En todas las respuestas: `Content-Security-Policy` (solo `'self'`, sin `unsafe-inline`), `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`; `Cache-Control: no-store` en la API. | Middleware `proteger` en `backend/app/main.py` |
| **Registro de eventos sin datos sensibles** | Una línea JSON por evento en stdout (Render → *Logs*). Lista de campos prohibidos (`password`, `token`, `cookie`, `notas`, `lesiones`, `alergias`, `condiciones`) que se descartan aunque se pasen por error. | `backend/app/seguridad.py` |
| **`monitoreo.yml`** | Cada 30 minutos y a demanda: `/health` responde `ok` (hasta 5 reintentos por el "despertar" del plan gratuito); la URL es HTTPS; están las 5 cabeceras de seguridad clave; la PWA carga; `/api/docs` **no** está publicada. | [`.github/workflows/monitoreo.yml`](../.github/workflows/monitoreo.yml) |
| **Alertas por correo** | Si el workflow falla, GitHub envía un correo. En los workflows programados (`schedule`), la notificación llega al usuario que creó el workflow o modificó por última vez su `cron`; debe tener activado *Settings → Notifications → Actions → Email* (*Only notify for failed workflows*). | Configuración de la cuenta de GitHub (guía de configuración, sección 2.7) |

### 2.1 Catálogo de eventos de seguridad

| Evento | Nivel | Campos | Cuándo |
|---|---|---|---|
| `login.ok` | INFO | `usuario_id`, `ip` | Inicio de sesión correcto |
| `login.fallido` | WARNING | `ip` | Usuario o contraseña incorrectos (no se registra el nombre probado) |
| `login.bloqueado_rate_limit` | WARNING | `ip`, `motivo` (`ip` o `cuenta`) | Sexto intento en 60 s → HTTP 429 |
| `logout` | INFO | `usuario_id` | Cierre de sesión (revoca los tokens) |
| `acceso.denegado` | WARNING | `usuario_id`, `objetivo_id` o `recurso`, `rol` | Intento de ver datos de otro usuario o de borrar un registro de salud ajeno |
| `csrf.bloqueado` | WARNING | `ip`, `ruta` | Petición con efecto desde otro origen |
| `salud.lectura_admin` | INFO | `admin_id`, `objetivo_id`, `recurso` | El admin consulta datos de salud de la atleta |
| `salud.perfil_guardado` | INFO | `usuario_id` | La atleta actualiza su perfil de salud |
| `usuario.inicial_creado` | INFO | `usuario_id`, `rol` | Arranque: se creó un usuario inicial |
| `error.interno` | ERROR | `ruta`, `tipo` (clase de la excepción) | Error no controlado (el cliente solo ve un 500 genérico) |

Ejemplo real de las líneas emitidas (prueba local):

```json
{"ts": "2026-12-23T04:15:22.147793+00:00", "evento": "login.ok", "usuario_id": 1, "ip": "testclient"}
{"ts": "2026-12-23T04:15:22.170042+00:00", "evento": "logout", "usuario_id": 1}
```

---

## 3. Procedimiento del simulacro (fuerza bruta contra el login)

**Solo contra nuestra URL de Render** y con la cuenta ficticia de la atleta. Se usa Windows PowerShell 5.1.

### 3.1 Preparación
1. Confirmar que la última ejecución de **Monitoreo** está en verde (estado normal).
2. Abrir Render → servicio → **Logs** en otra ventana.
3. Anotar la hora de inicio (UTC) para la línea de tiempo.

### 3.2 Ataque simulado: 12 intentos con contraseñas incorrectas

```powershell
$url = "https://<servicio>.onrender.com/api/auth/login"
$usuario = "<ATLETA_USUARIO>"   # la cuenta ficticia de la atleta
1..12 | ForEach-Object {
    $cuerpo = @{ nombre = $usuario; password = "intento-incorrecto-$_" } | ConvertTo-Json
    try {
        $r = Invoke-WebRequest -Uri $url -Method Post -ContentType "application/json" -Body $cuerpo -UseBasicParsing
        $codigo = [int]$r.StatusCode
    } catch {
        $codigo = [int]$_.Exception.Response.StatusCode
    }
    "{0:HH:mm:ss}  intento {1,2}  ->  HTTP {2}" -f (Get-Date).ToUniversalTime(), $_, $codigo
}
```

**Resultado esperado:** intentos 1–5 → `HTTP 401`; intentos 6–12 → `HTTP 429`.

### 3.3 Variante: cambiar la IP aparente (`X-Forwarded-For`)
Esperar **61 segundos** (fin de la ventana) y repetir añadiendo una IP distinta en cada intento:

```powershell
1..8 | ForEach-Object {
    $cuerpo = @{ nombre = $usuario; password = "otro-intento-$_" } | ConvertTo-Json
    try {
        $r = Invoke-WebRequest -Uri $url -Method Post -ContentType "application/json" -Body $cuerpo `
             -Headers @{ "X-Forwarded-For" = "203.0.113.$_" } -UseBasicParsing
        $codigo = [int]$r.StatusCode
    } catch {
        $codigo = [int]$_.Exception.Response.StatusCode
    }
    "{0:HH:mm:ss}  intento {1,2}  ->  HTTP {2}" -f (Get-Date).ToUniversalTime(), $_, $codigo
}
```

**Resultado esperado:** igualmente 5 × `401` y luego `429`, porque el límite **por cuenta** no depende de la IP.
**Qué observar en los logs:** si los eventos muestran `"ip": "203.0.113.x"`, el proxy de Render deja pasar la IP
enviada por el cliente (el límite por IP sería eludible y el control por cuenta es el que detiene el ataque); si
muestran siempre la IP real, el proxy la reemplaza. Anotar el resultado en el informe: es la verificación
pendiente de la amenaza S3 del Check 1.

### 3.4 Comprobación de la recuperación
Pasados 60 s, iniciar sesión en la PWA con la contraseña correcta: debe entrar (el bloqueo es temporal y no
deja la cuenta inutilizada).

---

## 4. Evidencias

| # | Evidencia (guía) | Enlace / archivo |
|---|---|---|
| 1 | Ejecución del workflow **Monitoreo** en verde | ✍️ `https://github.com/PabloPalaciosDev/proy-integracion/actions/runs/<id>` |
| 2 | **📸 CAPTURA de los logs** del incidente (`login.fallido` × 5 y `login.bloqueado_rate_limit`) | `docs/evidencias/07-logs-incidente.png` |

| 📸 Captura complementaria | Archivo |
|---|---|
| Salida de la consola de PowerShell con los 401 y 429 | `docs/evidencias/07-consola-ataque.png` |
| Resultado de la variante con `X-Forwarded-For` (consola y logs) | `docs/evidencias/07-variante-xff.png` |
| Correo de alerta de GitHub de una ejecución fallida de Monitoreo (opcional: se provoca vaciando temporalmente `URL_PUBLICA`, y después se restaura) | `docs/evidencias/07-alerta-correo.png` |

---

## 5. Informe de incidente

> ✍️ **COMPLETAR con los datos reales del simulacro.** Las horas se anotan en UTC, igual que el campo `ts` de
> los logs.

**Identificador:** INC-001 · **Tipo:** intento de fuerza bruta contra `/api/auth/login` (simulado y autorizado)
· **Severidad:** media · **Estado:** cerrado.

### 5.1 Línea de tiempo (UTC)

| Hora | Evento | Fuente |
|---|---|---|
| ✍️ hh:mm:ss | Inicio del ataque: primer intento fallido | Consola / log `login.fallido` |
| ✍️ hh:mm:ss | Quinto `login.fallido` desde la misma IP y contra la misma cuenta | Logs de Render |
| ✍️ hh:mm:ss | Sexto intento → `login.bloqueado_rate_limit` (HTTP 429): **contención automática** | Logs de Render |
| ✍️ hh:mm:ss | Intentos 7–12 rechazados con 429 sin llegar a verificar la contraseña | Logs de Render |
| ✍️ hh:mm:ss | El equipo revisa los logs y confirma que no hubo `login.ok` de la cuenta atacada durante el ataque | Logs de Render |
| ✍️ hh:mm:ss | Variante con `X-Forwarded-For`: resultado ✍️ | Consola y logs |
| ✍️ hh:mm:ss | Cierre: inicio de sesión legítimo correcto tras la ventana de 60 s | PWA |

### 5.2 Cómo se detectó
Por los eventos estructurados en los logs de Render: una ráfaga de `login.fallido` con la misma `ip` en pocos
segundos, seguida de `login.bloqueado_rate_limit`. El filtro `login.` en la vista *Logs* de Render los aísla.
El workflow Monitoreo confirmó en paralelo que el servicio siguió disponible (no hubo denegación de servicio).

### 5.3 Cómo se contuvo
Automáticamente, por el límite de intentos: 5 por minuto **por IP y por cuenta**. A partir del sexto intento la
API responde 429 **antes** de verificar la contraseña, así que el atacante no puede seguir probando. No fue
necesaria una acción manual. Ninguna cuenta quedó comprometida (no hay `login.ok` de la cuenta atacada en el
periodo).

### 5.4 Evidencia en los logs
✍️ Pegar aquí las líneas reales (sin editar) y adjuntar la captura `docs/evidencias/07-logs-incidente.png`.
Verificar que **no** aparece ninguna contraseña probada ni el nombre de la cuenta: los eventos solo contienen
`ts`, `evento`, `ip` y `motivo`.

```json
✍️ {"ts": "...", "evento": "login.fallido", "ip": "..."}
✍️ {"ts": "...", "evento": "login.bloqueado_rate_limit", "ip": "...", "motivo": "ip"}
```

### 5.5 Qué se mejoraría
1. **Alerta activa** por volumen: hoy la detección requiere mirar los logs; reenviarlos a un servicio de
   alertas (p. ej. *log stream* de Render hacia un SIEM) con una regla "≥ 10 `login.fallido` en 5 min".
2. **MFA** para el administrador, para que una contraseña adivinada no baste.
3. **Bloqueo progresivo** (ventanas cada vez más largas) en lugar de una ventana fija de 60 s.
4. **Limitador compartido** (Redis) si el servicio escala a varias instancias; hoy vive en la memoria de un proceso.
5. Revisar el resultado de la variante `X-Forwarded-For` y, si Render deja pasar la IP del cliente, tomar la IP
   que añade el proxy (la última de la cadena) en lugar de la primera.
