from fastapi import APIRouter, HTTPException, Request, Response, status

from app import seguridad
from app.auth import (
    SessionDep,
    SettingsDep,
    UsuarioDep,
    autenticar,
    borrar_cookie,
    crear_token,
    login_limiter,
    poner_cookie,
    revocar_sesiones,
    usuario_actual,
)
from app.schemas import LoginIn, UsuarioOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UsuarioOut, summary="Iniciar sesión (cookie HttpOnly)")
def login(
    datos: LoginIn,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
) -> UsuarioOut:
    ip = request.client.host if request.client else "desconocida"
    nombre = datos.nombre.strip()
    # Doble límite: por IP y por cuenta. El de cuenta frena la fuerza bruta aunque el atacante cambie de IP
    # (o falsifique X-Forwarded-For); el nombre no se registra en los logs.
    clave_ip, clave_cuenta = f"ip:{ip}", f"cuenta:{nombre.lower()}"
    for clave, motivo in ((clave_ip, "ip"), (clave_cuenta, "cuenta")):
        if not login_limiter.permitir(clave, settings.login_max_intentos, settings.login_ventana_seg):
            seguridad.evento("login.bloqueado_rate_limit", nivel=30, ip=ip, motivo=motivo)
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Demasiados intentos. Espera un minuto y vuelve a probar.",
            )
    usuario = autenticar(session, nombre, datos.password)
    if usuario is None:
        seguridad.evento("login.fallido", nivel=30, ip=ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    login_limiter.limpiar(clave_ip)
    login_limiter.limpiar(clave_cuenta)
    seguridad.evento("login.ok", usuario_id=usuario.id, ip=ip)
    poner_cookie(response, crear_token(usuario, settings), settings)  # type: ignore[arg-type]
    return UsuarioOut.model_validate(usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión (revoca el token)")
def logout(request: Request, response: Response, session: SessionDep, settings: SettingsDep) -> None:
    # Cierre de sesión real: además de borrar la cookie, el token deja de ser válido en el servidor
    try:
        usuario = usuario_actual(request, session, settings)
    except HTTPException:
        usuario = None  # sin sesión válida: solo se borra la cookie
    if usuario is not None:
        revocar_sesiones(session, usuario)
        seguridad.evento("logout", usuario_id=usuario.id)
    borrar_cookie(response, settings)


@router.get("/me", response_model=UsuarioOut, summary="Usuario actual")
def me(usuario: UsuarioDep) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)
