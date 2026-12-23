# Check 8 — Informe final

**Proyecto:** Gym App — entrenamiento gamificado con datos de salud
**Asignatura:** Aplicaciones Seguras (postgrado) · Universidad Tecnológica de Panamá
**Repositorio:** <https://github.com/PabloPalaciosDev/proy-integracion>
**URL pública:** ✍️ `https://<servicio>.onrender.com`

> **Qué pide la guía:** informe final con resumen de la aplicación, decisiones de seguridad más importantes,
> riesgos que quedan abiertos y cómo los atenderían, y lecciones aprendidas del uso de IA; defensa en clase de
> 10 minutos de presentación y 5 de preguntas, con una **demostración en vivo**: un cambio pequeño que viaja del
> commit a la URL pública pasando por los controles y la aprobación; aporte de cada integrante, descrito por el
> equipo.
> **Evidencias a entregar:** (1) enlace a este informe; (2) enlace a la presentación; (3) tabla de integrantes con
> el aporte de cada uno (sección 6).

---

## 1. Resumen de la aplicación

Gym App es una PWA de entrenamiento con dos roles. El **administrador** (entrenador) crea, importa y asigna
programas y consulta el progreso de la atleta. La **atleta** entrena con programa o libre, registra sus series,
gana XP, rachas y logros, y lleva un **registro de salud**: peso, IMC, sueño, agua, frecuencia cardiaca en
reposo, energía, dolor y un perfil con lesiones, alergias y condiciones médicas. Los datos de salud son el activo
más sensible: se cifran en reposo, solo su dueña puede modificarlos y cada consulta del administrador queda
auditada. Solo se usan datos ficticios.

**Arquitectura:** FastAPI + SQLite y una PWA React servidas desde una única imagen de contenedor (usuario sin
root), construida y escaneada en GitHub Actions, publicada en GHCR y desplegada en Render por digest tras una
aprobación manual.

**Recorrido del proyecto (8 checks):**

| Check | Resultado | Documento |
|---|---|---|
| 1 | DFD con 4 fronteras de confianza y 25 amenazas STRIDE | [01-modelo-de-amenazas.md](01-modelo-de-amenazas.md) |
| 2 | OWASP Top 10:2025 completo; 10 hallazgos con CWE y CVSS v3.1 | [02-analisis-de-vulnerabilidades.md](02-analisis-de-vulnerabilidades.md) |
| 3 | 27 controles enlazados a su código; 141 pruebas | [03-controles.md](03-controles.md) |
| 4 | SonarQube Cloud con Quality Gate bloqueante | [04-sast.md](04-sast.md) |
| 5 | Pipeline de 8 jobs con todos los controles de la guía | [05-pipeline.md](05-pipeline.md) |
| 6 | Render con despliegue por digest y matriz de responsabilidad | [06-nube.md](06-nube.md) |
| 7 | `/health`, cabeceras, eventos, Monitoreo y simulacro | [07-incidente.md](07-incidente.md) |

---

## 2. Decisiones de seguridad más importantes

| # | Decisión | Amenaza que atiende (Check 1 / 2) | Alternativa descartada y por qué |
|---|---|---|---|
| 1 | **Argon2id** para contraseñas y mismo trabajo de hash exista o no el usuario | S1 (fuerza bruta), enumeración | bcrypt: válido, pero Argon2id es *memory-hard* y es la primera recomendación de OWASP. |
| 2 | **JWT en cookie `HttpOnly` + `Secure` + `SameSite=Lax`** con **versión de sesión** para el cierre de sesión real | S4, H02 | JWT en `localStorage`: accesible desde JavaScript (XSS). Lista negra de tokens: más estado que una versión por usuario. |
| 3 | **Fail secure** en la configuración: en producción la app no arranca con secretos débiles o sin HTTPS | S2, H01 (9.1) | Confiar en que se configure bien: el hallazgo H01 demostró que un solo flag mal puesto abría la puerta. |
| 4 | **Control de acceso por rol y por objeto en el servidor**, 404 uniforme ante recursos ajenos | E1, E2, T1, T5, H10 | Ocultar botones en la interfaz: el cliente no es confiable (FT1). |
| 5 | **Cifrado en reposo** (Fernet) de los textos de salud, con la clave fuera de la BD | I4, H08 | Cifrar toda la BD: SQLite no lo trae y añadiría dependencias; los números sueltos (peso, horas) son mucho menos sensibles que un diagnóstico. |
| 6 | El admin **solo lee** la salud y cada lectura se **audita** | R3, privacidad | Que el admin editara: no lo necesita para su función (mínimo privilegio). |
| 7 | **Límite de intentos por IP y por cuenta** + eventos estructurados | S1, S3, D1, H09 | Solo por IP: eludible con muchas IP o con `X-Forwarded-For` falso. Bloqueo permanente: permitiría bloquear la cuenta de la víctima. |
| 8 | **Validación de `Origin`** además de `SameSite` | T6, H06 | Token CSRF: más complejo en una SPA del mismo origen y redundante con `Origin` + `SameSite`. |
| 9 | **Pipeline que no se puede saltar**: Quality Gate, Gitleaks, pip-audit/npm audit, Trivy, SBOM, ruleset sin bypass, `production` con aprobación, Actions por SHA | E3, E4, I2 | Escaneos solo informativos: la guía los penaliza y no protegen. |
| 10 | **Imagen única desplegada por digest** | Integridad (A08) | Desplegar `latest`: lo que se aprobó podría no ser lo que corre. |
| 11 | **Usuarios iniciales por secretos de entorno** (Render gratuito no tiene Shell) | I3, H07 | Endpoint de registro público: amplía la superficie de ataque y la guía exige roles controlados. |

---

## 3. Riesgos que quedan abiertos y cómo los atenderíamos

| Riesgo | Por qué sigue abierto | Cómo lo atenderíamos |
|---|---|---|
| Sin **MFA** para el administrador (CWE-308) | Fuera del alcance de la entrega | TOTP (RFC 6238) obligatorio para el rol `admin`. |
| **Disco efímero** en Render gratuito: se pierden los datos en cada despliegue | Limitación del plan gratuito; aceptado con datos ficticios | Disco persistente de Render o PostgreSQL gestionado, con copias diarias cifradas y prueba de restauración. |
| `DATOS_CLAVE` **sin rotación** | Rotar exige re-cifrar los datos existentes | Prefijo de versión (`enc2:`), lectura con la clave vieja y la nueva, y re-cifrado en segundo plano. |
| Limitador **en memoria** de un solo proceso | Suficiente con una instancia | Redis compartido si se escala horizontalmente. |
| El bloqueo por cuenta permite **bloquear 60 s** una cuenta ajena | Contrapartida de frenar la fuerza bruta distribuida | CAPTCHA o retardo progresivo en lugar de bloqueo duro. |
| **IP del cliente** según `X-Forwarded-For` | Depende del proxy de Render (se verifica en el Check 7) | Tomar la IP que añade el proxy (la última) si Render deja pasar la del cliente. |
| Trivy con `ignore-unfixed` | Las vulnerabilidades sin parche no pueden corregirse con una actualización | Revisión semanal y cambio de imagen base (p. ej. *distroless*) si aparece una crítica sin arreglo. |
| **Alertas** solo por fallo del monitoreo, no por volumen de ataques | Render gratuito no ofrece reglas de alerta sobre logs | *Log stream* hacia un SIEM con regla de umbral de `login.fallido`. |
| Auditoría de **cambios de programas** incompleta (R1) | Se priorizó la auditoría de salud | Evento `programa.modificado` con actor, objeto y diferencia. |
| JWT de 24 h (configurable) sin **renovación** | Suficiente para la demo | Token corto (15 min) + refresco rotatorio. |

---

## 4. Lecciones aprendidas del uso de IA

1. **Acelera, pero no decide.** El agente generó en poco tiempo el módulo de salud, las pruebas y los workflows;
   el equipo tuvo que revisar cada línea, porque responde por todo el código en la defensa (regla C.1).
2. **Las dependencias y las Actions se verifican.** Los SHA de las Actions se resolvieron contra los repositorios
   oficiales; en dos casos el primer SHA era el del objeto de etiqueta y no servía. Cada paquete nuevo
   (`cryptography`, `pytest-cov`) se comprobó antes de añadirlo (regla C.3, *slopsquatting*).
3. **Pedir la seguridad explícitamente y exigir la prueba.** Pedir "cifrado y control por objeto" no basta; pedir
   "y una prueba que demuestre que la BD guarda texto cifrado y que un id ajeno da 404" sí funcionó.
4. **Las pruebas destapan errores del agente.** Un arranque de extremo a extremo reveló que el manejador global de
   errores fallaba con `TypeError` (choque de nombres de parámetro); ninguna prueba unitaria lo había cubierto.
5. **El agente no conoce el contexto del equipo.** Organización de SonarQube, URL de Render, integrantes:
   quedaron como marcadores ✍️ en lugar de valores inventados.
6. **Sin excepciones para el código generado.** Pasa por el mismo SAST, el mismo pipeline y la misma revisión
   (regla C.4).

Detalle completo en [USO_DE_IA.md](../USO_DE_IA.md).

---

## 5. Presentación y demostración en vivo

- **Presentación:** ✍️ enlace.
- **Guiones:** [GUION_1_PROPUESTA_Y_MODELO_DE_AMENAZAS.md](../GUION_1_PROPUESTA_Y_MODELO_DE_AMENAZAS.md) y
  [GUION_2_OWASP_TOP10.md](../GUION_2_OWASP_TOP10.md).

**Demostración en vivo (guía):** un cambio pequeño que viaja del commit a la URL pública.

1. Rama `demo/cambio-visible` con un cambio mínimo y visible (p. ej. el texto del subtítulo de la pantalla de inicio).
2. Commit y push → abrir el PR → los 6 checks corren (backend, frontend, dependencias, Gitleaks, SonarQube, imagen con Trivy).
3. Otro integrante aprueba el PR (ruleset) → fusionar en `main`.
4. El pipeline de `main` se detiene en **`publicar`** esperando aprobación → aprobar en *Review deployments*.
5. `publicar` sube la imagen y muestra su **digest** → aprobar **`desplegar`** → Render despliega ese digest.
6. Abrir la URL pública y mostrar el cambio. Mostrar en Render que la imagen desplegada tiene el mismo digest.

Duración aproximada: 8–12 minutos de pipeline; conviene **lanzarlo al inicio de la presentación** y volver a él al
final. Plan B: una ejecución completa grabada o capturada el día anterior.

---

## 6. Aporte de cada integrante

✍️ **COMPLETAR por el equipo** (la guía pide que lo describa el equipo; el historial de commits del repositorio
debe reflejarlo).

| Integrante | Usuario de GitHub | Aporte |
|---|---|---|
| ✍️ | ✍️ | ✍️ |
| ✍️ | ✍️ | ✍️ |
