"""Cifrado en reposo (Fernet: AES-128-CBC + HMAC-SHA256) de los campos de salud de texto libre.

La clave sale de DATOS_CLAVE (Fernet, base64 urlsafe de 32 bytes). Si no se define, se deriva de SECRET_KEY con
HKDF para que el despliegue siga funcionando, pero en producción conviene una clave propia y rotable.
"""

import base64
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.config import get_settings

PREFIJO = "enc1:"


@lru_cache
def _fernet(datos_clave: str, secret_key: str) -> Fernet:
    if datos_clave:
        return Fernet(datos_clave.encode())
    derivada = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"gym-app/datos-salud").derive(
        secret_key.encode()
    )
    return Fernet(base64.urlsafe_b64encode(derivada))


def _f() -> Fernet:
    s = get_settings()
    return _fernet(s.datos_clave, s.secret_key)


def cifrar(texto: str | None) -> str | None:
    if not texto:
        return None
    return PREFIJO + _f().encrypt(texto.encode()).decode()


def descifrar(valor: str | None) -> str | None:
    if not valor:
        return None
    if not valor.startswith(PREFIJO):
        return valor  # dato anterior al cifrado
    try:
        return _f().decrypt(valor.removeprefix(PREFIJO).encode()).decode()
    except InvalidToken:
        # Clave rotada o dato manipulado: no se revela nada
        return None
