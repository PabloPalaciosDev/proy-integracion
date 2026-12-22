# Informe final — Gym App con datos de salud

## 1. Resumen de la aplicación

App web gamificada de entrenamiento con dos roles: **admin** (entrenador: crea programas y consulta a la atleta) y
**atleta** (registra sesiones, gana XP y logros). El módulo de **salud** guarda peso, IMC, sueño, agua, frecuencia
cardiaca en reposo, energía, dolor y un perfil con lesiones, alergias y condiciones médicas. Solo datos ficticios.

Arquitectura: FastAPI + SQLite y una PWA en React servidas desde una sola imagen de contenedor, publicada en GHCR
y desplegada en Render por el pipeline.

## 2. Decisiones de seguridad más importantes

| Decisión | Amenaza que atiende |
|---|---|
| Argon2id, cookie HttpOnly + Secure + SameSite, JWT con expiración, cierre de sesión real | Robo de credenciales y de sesión |
| Acceso por rol y por objeto; el admin solo **lee** la salud y cada lectura queda auditada | IDOR, abuso del rol privilegiado |
| Cifrado en reposo (Fernet) de lesiones, alergias, condiciones y notas | Divulgación si se filtra la base de datos |
| Validación de `Origin` + SameSite + CORS acotado | CSRF |
| Límite de intentos + eventos de seguridad en JSON sin datos sensibles | Fuerza bruta, detección |
| CSP estricta, HSTS, cabeceras de seguridad, docs de la API apagadas, errores sin traza | XSS, clickjacking, fuga de información |
| Pipeline: Quality Gate, Gitleaks, pip-audit/npm audit, Trivy, SBOM, `production` con aprobación, Actions por SHA | Código vulnerable, secretos, cadena de suministro |
| Despliegue por digest de la imagen escaneada; contenedor sin root | Imagen alterada entre el escaneo y producción |

## 3. Riesgos que quedan abiertos

| Riesgo | Cómo lo atenderíamos |
|---|---|
| `DATOS_CLAVE` sin rotación automática | Versionar la clave (prefijo `enc2:`) y re-cifrar en segundo plano |
| Rate limit en memoria y solo por IP | Bloqueo también por cuenta; almacén compartido (Redis) si hay varias instancias |
| Sin MFA para el administrador | TOTP para el rol admin |
| Disco efímero en Render gratuito | Disco persistente o PostgreSQL gestionado, con copias |
| JWT de 7 días sin revocación en servidor | Expiración más corta con refresco, o lista de revocación |
| Trivy ignora vulnerabilidades sin arreglo | Revisión semanal y cambio de imagen base si aparecen críticas |
| Sin alerta activa por volumen de `login.fallido` | Enviar los logs a un SIEM o a una alerta de Render |

## 4. Lecciones aprendidas del uso de IA

- Acelera el andamiaje (modelos, pruebas, workflows), pero todo se verificó: los SHA de las Actions se resolvieron
  contra los repositorios oficiales y cada dependencia nueva se comprobó antes de añadirla.
- Pedir la seguridad de forma explícita y exigir pruebas que la demuestren (IDOR, cifrado en la BD, fuerza bruta)
  dio mejor resultado que revisar al final.
- El agente no conoce los datos del equipo (organización de Sonar, URL de Render, integrantes): dejamos marcadores en
  lugar de valores inventados.
- Detalle en [USO_DE_IA.md](../USO_DE_IA.md).

## 5. Aporte de cada integrante

| Integrante | Usuario de GitHub | Aporte |
|---|---|---|
| _(completar)_ | | |

## 6. Presentación

Enlace: _(pendiente)_. Demostración en vivo: un cambio pequeño en un PR → checks en verde → aprobación de otro
integrante → merge → aprobación de `production` → `desplegar` → cambio visible en la URL de Render.
