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
    if not login_limiter.permitir(ip, settings.login_max_intentos, settings.login_ventana_seg):
        seguridad.evento("login.bloqueado_rate_limit", nivel=30, ip=ip)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Demasiados intentos. Espera un minuto y vuelve a probar.",
        )
    usuario = autenticar(session, datos.nombre.strip(), datos.password)
    if usuario is None:
        seguridad.evento("login.fallido", nivel=30, ip=ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    login_limiter.limpiar(ip)
    seguridad.evento("login.ok", usuario_id=usuario.id, ip=ip)
    poner_cookie(response, crear_token(usuario.id, settings), settings)  # type: ignore[arg-type]
    return UsuarioOut.model_validate(usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión")
def logout(response: Response, settings: SettingsDep) -> None:
    borrar_cookie(response, settings)


@router.get("/me", response_model=UsuarioOut, summary="Usuario actual")
def me(usuario: UsuarioDep) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)
