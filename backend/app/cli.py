"""CLI de administración (no hay registro público).

Uso:
    uv run python -m app.cli crear-usuario --nombre ana --rol atleta
    uv run python -m app.cli cambiar-password --nombre ana
La contraseña se pide siempre por consola sin mostrarse: no se acepta como argumento, porque quedaría en el
historial de la terminal y en la lista de procesos.
"""

import argparse
import getpass
import sys

from sqlmodel import Session, select

from app.auth import hashear_password
from app.db import crear_tablas, engine
from app.models import ProgresoUsuario, Rol, Usuario


def _pedir_password() -> str:
    p1 = getpass.getpass("Contraseña: ")
    p2 = getpass.getpass("Repite la contraseña: ")
    if p1 != p2:
        sys.exit("Las contraseñas no coinciden.")
    return p1


def crear_usuario(nombre: str, rol: Rol, password: str) -> Usuario:
    if len(password) < 8:
        sys.exit("La contraseña debe tener al menos 8 caracteres.")
    crear_tablas()
    with Session(engine) as session:
        if session.exec(select(Usuario).where(Usuario.nombre == nombre)).first():
            sys.exit(f"Ya existe un usuario llamado '{nombre}'.")
        usuario = Usuario(nombre=nombre, rol=rol, password_hash=hashear_password(password))
        session.add(usuario)
        session.commit()
        session.refresh(usuario)
        session.add(ProgresoUsuario(usuario_id=usuario.id))  # type: ignore[arg-type]
        session.commit()
        session.refresh(usuario)
        session.expunge(usuario)
        return usuario


def cambiar_password(nombre: str, password: str) -> None:
    if len(password) < 8:
        sys.exit("La contraseña debe tener al menos 8 caracteres.")
    crear_tablas()
    with Session(engine) as session:
        usuario = session.exec(select(Usuario).where(Usuario.nombre == nombre)).first()
        if usuario is None:
            sys.exit(f"No existe el usuario '{nombre}'.")
        usuario.password_hash = hashear_password(password)
        # Cambiar la contraseña cierra todas las sesiones abiertas de ese usuario
        usuario.sesion_version = (usuario.sesion_version or 0) + 1
        session.add(usuario)
        session.commit()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="app.cli", description="Administración de gym-app")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_crear = sub.add_parser("crear-usuario", help="Crear un usuario")
    p_crear.add_argument("--nombre", required=True)
    p_crear.add_argument("--rol", choices=[r.value for r in Rol], default=Rol.atleta.value)

    p_pass = sub.add_parser("cambiar-password", help="Cambiar la contraseña de un usuario")
    p_pass.add_argument("--nombre", required=True)

    args = parser.parse_args(argv)
    if args.comando == "crear-usuario":
        u = crear_usuario(args.nombre.strip(), Rol(args.rol), _pedir_password())
        print(f"Usuario creado: {u.nombre} ({u.rol.value}), id={u.id}")
    elif args.comando == "cambiar-password":
        cambiar_password(args.nombre.strip(), _pedir_password())
        print("Contraseña actualizada.")


if __name__ == "__main__":
    main()
