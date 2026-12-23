"""Usuarios iniciales desde variables de entorno.

El plan gratuito de Render no ofrece Shell para ejecutar la CLI y su disco es efímero, así que en cada arranque
se crean el admin y la atleta de demostración si no existen. Las contraseñas llegan como secretos del entorno
(nunca en el repositorio), se guardan con Argon2id y nunca se escriben en los logs. Un usuario que ya existe
no se modifica.
"""

from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from app import seguridad
from app.auth import hashear_password
from app.config import Settings
from app.db import engine as engine_por_defecto
from app.models import ProgresoUsuario, Rol, Usuario

MIN_LONGITUD_PASSWORD = 12


def crear_usuarios_iniciales(settings: Settings, eng: Engine | None = None) -> list[str]:
    pares = [
        (settings.admin_usuario, settings.admin_password, Rol.admin),
        (settings.atleta_usuario, settings.atleta_password, Rol.atleta),
    ]
    creados: list[str] = []
    with Session(eng or engine_por_defecto) as session:
        for nombre, password, rol in pares:
            nombre = nombre.strip()
            if not nombre and not password:
                continue
            if not nombre or len(password) < MIN_LONGITUD_PASSWORD:
                # Configuración incompleta o contraseña débil: se detiene el arranque (falla segura)
                raise RuntimeError(
                    f"Usuario inicial ({rol.value}) mal configurado: requiere nombre y contraseña de al menos "
                    f"{MIN_LONGITUD_PASSWORD} caracteres."
                )
            if session.exec(select(Usuario).where(Usuario.nombre == nombre)).first():
                continue
            usuario = Usuario(nombre=nombre, rol=rol, password_hash=hashear_password(password))
            session.add(usuario)
            session.commit()
            session.refresh(usuario)
            session.add(ProgresoUsuario(usuario_id=usuario.id))  # type: ignore[arg-type]
            session.commit()
            seguridad.evento("usuario.inicial_creado", usuario_id=usuario.id, rol=rol.value)
            creados.append(nombre)
    return creados
