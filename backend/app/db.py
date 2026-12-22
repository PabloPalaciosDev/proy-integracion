"""Engine SQLite y creación de tablas."""

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings


def _crear_engine(url: str) -> Engine:
    if url.startswith("sqlite:///"):
        ruta = url.removeprefix("sqlite:///")
        if ruta and ruta != ":memory:":
            Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args={"check_same_thread": False})


engine = _crear_engine(get_settings().database_url)


@event.listens_for(Engine, "connect")
def _sqlite_pragmas(dbapi_conn, _record) -> None:  # pragma: no cover - trivial
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def crear_tablas(eng: Engine | None = None) -> None:
    from app import models  # noqa: F401  (registra los modelos)
    from app.migraciones import migrar
    from app.services.catalogo import sembrar_catalogo
    from app.services.logros import sembrar_logros

    eng = eng or engine
    SQLModel.metadata.create_all(eng)  # tablas nuevas
    migrar(eng)  # columnas nuevas/cambiadas en tablas existentes (con copia de seguridad)
    with Session(eng) as session:
        sembrar_logros(session)
        sembrar_catalogo(session)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
