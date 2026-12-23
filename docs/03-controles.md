# Check 3 — Controles de seguridad implementados

Cada control enlaza a las líneas exactas que lo implementan (enlaces permanentes al commit `f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c`).

| # | Control | Requisito | Implementación |
|---|---|---|---|
| 1 | Contraseñas con **Argon2id** (pwdlib), nunca en claro | Contraseñas | [auth.py L19-L27](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L19-L27) |
| 2 | Mismo tiempo de respuesta si el usuario no existe y mensaje único «Usuario o contraseña incorrectos» (anti-enumeración) | Contraseñas / errores | [auth.py L31-L43](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L31-L43) |
| 3 | JWT con expiración en cookie `HttpOnly`, `Secure` y `SameSite=Lax` | Sesiones | [auth.py L46-L61](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L46-L61) |
| 4 | Cierre de sesión real (borra la cookie con los mismos atributos) | Sesiones | [auth.py L64-L71](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L64-L71), [routers/auth.py L44-L46](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/routers/auth.py#L44-L46) |
| 5 | Control de acceso por **rol** (`AdminDep`) | Acceso | [auth.py L97-L103](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L97-L103) |
| 6 | Control de acceso por **objeto**: cada quien ve lo suyo; el admin solo lee con `?usuario_id=` | Acceso | [auth.py L106-L116](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L106-L116) |
| 7 | IDOR en salud: borrar un registro ajeno responde 404 igual que uno inexistente (ni el admin) | Acceso | [routers/salud.py L113-L121](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/routers/salud.py#L113-L121) |
| 8 | Validación de entradas con rangos (peso, FC, dolor, longitud de textos) | Validación | [schemas.py L374-L399](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/schemas.py#L374-L399) |
| 9 | ORM (SQLModel): consultas parametrizadas, sin SQL armado con texto | Validación | [routers/salud.py L74-L89](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/routers/salud.py#L74-L89) |
| 10 | Datos de salud **cifrados en reposo** (Fernet: AES + HMAC) | Datos | [cifrado.py L19-L49](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/cifrado.py#L19-L49), [routers/salud.py L59-L71](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/routers/salud.py#L59-L71) |
| 11 | CSRF: cookie SameSite + validación de `Origin`/`Sec-Fetch-Site` en métodos con efecto + CORS acotado | CSRF | [main.py L38-L44](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L38-L44), [main.py L70-L95](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L70-L95) |
| 12 | Límite de intentos de login (5 por minuto e IP) | Fuerza bruta | [auth.py L119-L142](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/auth.py#L119-L142), [routers/auth.py L19-L41](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/routers/auth.py#L19-L41) |
| 13 | Errores sin detalle interno (manejador global) | Errores | [main.py L98-L102](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L98-L102) |
| 14 | Secretos solo en variables de entorno; no arranca con una `SECRET_KEY` débil | Secretos | [config.py L51-L64](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/config.py#L51-L64) |
| 15 | Cabeceras de seguridad (CSP estricta, HSTS, nosniff, frame DENY) y `Cache-Control: no-store` | Defensa en profundidad | [main.py L61-L65](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L61-L65), [main.py L70-L95](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L70-L95) |
| 16 | Documentación interactiva de la API apagada en producción | Superficie de ataque | [main.py L27-L36](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/main.py#L27-L36) |
| 17 | La PWA se sirve sin poder salir de su carpeta (`../`) ni tapar `/api` | Validación | [estaticos.py L11-L36](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/estaticos.py#L11-L36) |
| 18 | Registro de eventos de seguridad sin datos sensibles (campos prohibidos) | Auditoría | [seguridad.py L26-L31](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/app/seguridad.py#L26-L31) |

## Pruebas que demuestran los controles

- [test_salud.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/tests/test_salud.py): cifrado en la BD, IDOR, rangos, CSRF, cabeceras, auditoría del admin, fuerza bruta.
- [test_permisos.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/tests/test_permisos.py): permisos por rol y por objeto.
- [test_auth.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/tests/test_auth.py): login, cookie, cierre de sesión y límite de intentos.
- [test_estaticos.py](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/backend/tests/test_estaticos.py): la PWA no permite recorrer directorios.

## Uso de IA

Ver [USO_DE_IA.md](https://github.com/PabloPalaciosDev/proy-integracion/blob/f1f329aa940eeb3f9a969c7c8c6c25bab9b33d7c/USO_DE_IA.md).
