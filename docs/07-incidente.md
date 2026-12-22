# Check 7 — Informe de incidente (simulacro)

> Completar con las horas y capturas reales al ejecutar el simulacro contra **nuestra propia** aplicación.

## Simulacro: fuerza bruta contra `/api/auth/login`

Cómo reproducirlo (solo contra nuestro dominio):

```powershell
1..12 | ForEach-Object { curl.exe -s -o NUL -w "%{http_code}`n" -X POST https://<servicio>.onrender.com/api/auth/login -H "Content-Type: application/json" -d "{\"nombre\":\"ana\",\"password\":\"intento$_\"}" }
```

Resultado esperado: cinco `401` seguidos de `429`.

## Línea de tiempo (UTC)
| Hora | Evento |
|---|---|
| hh:mm | Inicio del ataque simulado (12 intentos en < 1 min) |
| hh:mm | Primeros `login.fallido` en los logs |
| hh:mm | `login.bloqueado_rate_limit`: el control detiene el ataque (HTTP 429) |
| hh:mm | Revisión de logs y cierre del incidente |

## Detección
Cada intento genera una línea JSON en el log de Render (*Logs* del servicio; stdout del contenedor), sin contraseña ni nombre de usuario:

```json
{"ts":"…","evento":"login.fallido","ip":"203.0.113.7"}
{"ts":"…","evento":"login.bloqueado_rate_limit","ip":"203.0.113.7"}
```

Más el workflow **Monitoreo** (cada 30 min): si la app deja de responder o pierde cabeceras de seguridad, falla y GitHub envía correo al equipo.

## Contención
El límite de 5 intentos por minuto y por IP (`LOGIN_MAX_INTENTOS`, `LOGIN_VENTANA_SEG`) respondió `429` a partir del sexto intento. Ninguna cuenta se vio comprometida.

## Evidencia
Captura de los logs de Render en `docs/evidencias/incidente-logs.png` _(pendiente)_. Prueba automatizada equivalente: `test_fuerza_bruta_queda_registrada_y_se_detiene` en `backend/tests/test_salud.py`.

## Mejoras propuestas
- Bloqueo por **cuenta** además de por IP (ataques distribuidos).
- Limitador compartido (Redis) si hay más de un proceso.
- Alerta activa (correo/webhook) cuando haya más de N `login.fallido` en 5 minutos.
- MFA para el rol administrador.
