"""Hashing de contraseñas, JWT en cookie y dependencias de permisos."""

import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from pwdlib import PasswordHash
from sqlmodel import Session

from app import seguridad
from app.config import Settings, get_settings
from app.db import get_session
from app.models import Rol, Usuario

_hasher = PasswordHash.recommended()  # argon2


def hashear_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


# Hash fijo para igualar tiempos cuando el usuario no existe
_HASH_FALSO = hashear_password("usuario-inexistente")


def autenticar(session: Session, nombre: str, password: str) -> Usuario | None:
    from sqlmodel import select

    usuario = session.exec(select(Usuario).where(Usuario.nombre == nombre)).first()
    if usuario is None:
        verificar_password(password, _HASH_FALSO)
        return None
    if not verificar_password(password, usuario.password_hash):
        return None
    return usuario


def crear_token(usuario_id: int, settings: Settings) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=settings.jwt_expira_minutos)
    payload = {"sub": str(usuario_id), "exp": exp}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algoritmo)


def poner_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.cookie_nombre,
        value=token,
        max_age=settings.jwt_expira_minutos * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def borrar_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.cookie_nombre,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def usuario_actual(request: Request, session: SessionDep, settings: SettingsDep) -> Usuario:
    no_auth = HTTPException(status.HTTP_401_UNAUTHORIZED, "No has iniciado sesión")
    token = request.cookies.get(settings.cookie_nombre)
    if not token:
        raise no_auth
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algoritmo])
        usuario_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise no_auth from None
    usuario = session.get(Usuario, usuario_id)
    if usuario is None:
        raise no_auth
    return usuario


UsuarioDep = Annotated[Usuario, Depends(usuario_actual)]


def requiere_admin(usuario: UsuarioDep) -> Usuario:
    if usuario.rol != Rol.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el administrador puede hacer esto")
    return usuario


AdminDep = Annotated[Usuario, Depends(requiere_admin)]


def resolver_usuario_objetivo(usuario: Usuario, usuario_id: int | None, session: Session) -> Usuario:
    """El admin puede consultar a otro usuario con ?usuario_id=; la atleta solo a sí misma."""
    if usuario_id is None or usuario_id == usuario.id:
        return usuario
    if usuario.rol != Rol.admin:
        seguridad.evento("acceso.denegado", nivel=30, usuario_id=usuario.id, objetivo_id=usuario_id)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes ver datos de otro usuario")
    objetivo = session.get(Usuario, usuario_id)
    if objetivo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    return objetivo


class RateLimiter:
    """Rate limit en memoria por clave (IP). Suficiente para un solo proceso."""

    def __init__(self) -> None:
        self._intentos: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def permitir(self, clave: str, maximo: int, ventana_seg: int) -> bool:
        ahora = time.monotonic()
        with self._lock:
            cola = self._intentos[clave]
            while cola and ahora - cola[0] > ventana_seg:
                cola.popleft()
            if len(cola) >= maximo:
                return False
            cola.append(ahora)
            return True

    def limpiar(self, clave: str | None = None) -> None:
        with self._lock:
            if clave is None:
                self._intentos.clear()
            else:
                self._intentos.pop(clave, None)


login_limiter = RateLimiter()
