"""Migraciones mínimas de SQLite (no usamos Alembic).

`create_all` crea tablas nuevas pero no modifica las existentes. Este módulo:

1. Reconstruye una tabla si una columna pasó de NOT NULL a opcional (SQLite no permite
   cambiarlo con ALTER TABLE). Usa el procedimiento oficial: tabla nueva, copiar, borrar, renombrar.
2. Agrega las columnas nuevas que falten (deben ser opcionales o tener valor por defecto).

Antes de cambiar nada hace una copia del archivo de la base (`gym.db.bak-AAAAMMDD-HHMMSS`).
Si el esquema ya está al día no hace nada.
"""

import logging
import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import Engine, MetaData, Table, inspect
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlmodel import SQLModel

log = logging.getLogger("gym.migraciones")


def _columnas(conn, tabla: str) -> dict[str, dict]:
    return {fila[1]: {"notnull": bool(fila[3])} for fila in conn.exec_driver_sql(f'PRAGMA table_info("{tabla}")')}


def _necesita_reconstruir(conn, tabla: Table) -> bool:
    actuales = _columnas(conn, tabla.name)
    for col in tabla.columns:
        if col.name in actuales and actuales[col.name]["notnull"] and col.nullable and not col.primary_key:
            return True
    return False


def _columnas_faltantes(conn, tabla: Table) -> list:
    actuales = _columnas(conn, tabla.name)
    return [c for c in tabla.columns if c.name not in actuales]


def _respaldar(engine: Engine) -> Path | None:
    """Copia consistente con la API de backup de SQLite (incluye lo pendiente en el WAL)."""
    ruta = engine.url.database
    if not ruta or ruta == ":memory:" or not Path(ruta).exists():
        return None
    destino = Path(f"{ruta}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    origen = sqlite3.connect(ruta)
    copia = sqlite3.connect(destino)
    try:
        origen.backup(copia)
    finally:
        copia.close()
        origen.close()
    return destino


def _reconstruir(cur, tabla: Table, dialecto) -> None:
    nombre = tabla.name
    temporal = f"{nombre}__nueva"
    actuales = [fila[1] for fila in cur.execute(f'PRAGMA table_info("{nombre}")').fetchall()]
    lista = ", ".join(f'"{c}"' for c in actuales if c in tabla.columns)

    # Los índices tienen nombre global: se borran los viejos y se recrean al final
    indices = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (nombre,)
    ).fetchall()
    for (indice,) in indices:
        cur.execute(f'DROP INDEX "{indice}"')

    # La copia necesita las demás tablas en su MetaData para resolver las claves foráneas
    meta = MetaData()
    for otra in SQLModel.metadata.tables.values():
        otra.to_metadata(meta)
    copia = tabla.to_metadata(meta, name=temporal)
    cur.execute(str(CreateTable(copia).compile(dialect=dialecto)))
    cur.execute(f'INSERT INTO "{temporal}" ({lista}) SELECT {lista} FROM "{nombre}"')
    cur.execute(f'DROP TABLE "{nombre}"')
    cur.execute(f'ALTER TABLE "{temporal}" RENAME TO "{nombre}"')
    for indice in tabla.indexes:
        cur.execute(str(CreateIndex(indice).compile(dialect=dialecto)))


def migrar(engine: Engine) -> list[str]:
    """Pone el esquema al día. Devuelve la lista de cambios aplicados (vacía si no hubo)."""
    from app import models  # noqa: F401  (registra los modelos)

    existentes = set(inspect(engine).get_table_names())
    tablas = [t for t in SQLModel.metadata.sorted_tables if t.name in existentes]

    with engine.connect() as conn:
        reconstruir = [t for t in tablas if _necesita_reconstruir(conn, t)]
        agregar = {t.name: _columnas_faltantes(conn, t) for t in tablas if t not in reconstruir}
        agregar = {k: v for k, v in agregar.items() if v}

    if not reconstruir and not agregar:
        return []

    respaldo = _respaldar(engine)
    if respaldo:
        log.warning("Migrando la base de datos. Copia de seguridad en %s", respaldo)

    cambios: list[str] = []
    crudo = engine.raw_connection()
    try:
        dbapi = crudo.driver_connection
        dbapi.isolation_level = None  # control manual de la transacción (BEGIN/COMMIT explícitos)
        cur = dbapi.cursor()
        # Las claves foráneas se desactivan fuera de la transacción (exigencia de SQLite)
        cur.execute("PRAGMA foreign_keys=OFF")
        cur.execute("BEGIN")
        try:
            for tabla in reconstruir:
                _reconstruir(cur, tabla, engine.dialect)
                cambios.append(f"reconstruida {tabla.name}")
            for nombre, columnas in agregar.items():
                for c in columnas:
                    tipo = c.type.compile(dialect=engine.dialect)
                    cur.execute(f'ALTER TABLE "{nombre}" ADD COLUMN "{c.name}" {tipo}')
                    cambios.append(f"columna {nombre}.{c.name}")
            problemas = cur.execute("PRAGMA foreign_key_check").fetchall()
            if problemas:
                raise RuntimeError(f"La migración dejó claves foráneas rotas: {problemas[:5]}")
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise
        finally:
            cur.execute("PRAGMA foreign_keys=ON")
    finally:
        crudo.close()
    for c in cambios:
        log.warning("Migración: %s", c)
    return cambios
