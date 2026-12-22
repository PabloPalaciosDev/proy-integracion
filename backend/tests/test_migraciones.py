"""Migración desde el esquema anterior (sesión ligada siempre a un día de programa)."""

import sqlite3

from sqlmodel import create_engine

from app.db import crear_tablas
from app.migraciones import migrar

# DDL exacto que generaba la versión anterior (sacado de una base real creada con ese código)
ESQUEMA_VIEJO = """
CREATE TABLE usuario (id INTEGER NOT NULL, nombre VARCHAR NOT NULL, password_hash VARCHAR NOT NULL,
    rol VARCHAR(6) NOT NULL, PRIMARY KEY (id));
CREATE TABLE programa (id INTEGER NOT NULL, nombre VARCHAR NOT NULL, semanas_total INTEGER NOT NULL,
    creado_por INTEGER NOT NULL, PRIMARY KEY (id), FOREIGN KEY(creado_por) REFERENCES usuario (id));
CREATE TABLE dia_entrenamiento (id INTEGER NOT NULL, programa_id INTEGER NOT NULL, semana INTEGER NOT NULL,
    numero_dia INTEGER NOT NULL, nombre VARCHAR NOT NULL, url_playlist VARCHAR, notas VARCHAR, PRIMARY KEY (id),
    UNIQUE (programa_id, semana, numero_dia), FOREIGN KEY(programa_id) REFERENCES programa (id));
CREATE TABLE ejercicio_prescrito (id INTEGER NOT NULL, dia_id INTEGER NOT NULL, orden INTEGER NOT NULL,
    nombre VARCHAR NOT NULL, series INTEGER NOT NULL, reps_min INTEGER NOT NULL, reps_max INTEGER NOT NULL,
    rir_objetivo INTEGER, descanso_seg INTEGER, notas VARCHAR, PRIMARY KEY (id),
    FOREIGN KEY(dia_id) REFERENCES dia_entrenamiento (id));
CREATE TABLE sesion (
    id INTEGER NOT NULL, usuario_id INTEGER NOT NULL, dia_id INTEGER NOT NULL, fecha DATE NOT NULL,
    completada BOOLEAN NOT NULL, duracion_min INTEGER, sensacion INTEGER, notas VARCHAR,
    xp_ganado INTEGER NOT NULL, PRIMARY KEY (id),
    FOREIGN KEY(usuario_id) REFERENCES usuario (id), FOREIGN KEY(dia_id) REFERENCES dia_entrenamiento (id));
CREATE INDEX ix_sesion_dia_id ON sesion (dia_id);
CREATE INDEX ix_sesion_fecha ON sesion (fecha);
CREATE INDEX ix_sesion_usuario_id ON sesion (usuario_id);
CREATE TABLE serie_realizada (
    id INTEGER NOT NULL, sesion_id INTEGER NOT NULL, ejercicio_prescrito_id INTEGER NOT NULL,
    numero_serie INTEGER NOT NULL, peso_kg FLOAT, reps INTEGER, rir_real INTEGER, PRIMARY KEY (id),
    UNIQUE (sesion_id, ejercicio_prescrito_id, numero_serie),
    FOREIGN KEY(sesion_id) REFERENCES sesion (id),
    FOREIGN KEY(ejercicio_prescrito_id) REFERENCES ejercicio_prescrito (id));
CREATE INDEX ix_serie_realizada_sesion_id ON serie_realizada (sesion_id);
CREATE INDEX ix_serie_realizada_ejercicio_prescrito_id ON serie_realizada (ejercicio_prescrito_id);

INSERT INTO usuario VALUES (1, 'admin', 'x', 'admin'), (2, 'ana', 'x', 'atleta');
INSERT INTO programa VALUES (1, 'Viejo', 1, 1);
INSERT INTO dia_entrenamiento VALUES (1, 1, 1, 1, 'Pierna', NULL, NULL);
INSERT INTO ejercicio_prescrito VALUES (1, 1, 1, 'Sentadilla con barra', 3, 8, 10, 2, 90, NULL);
INSERT INTO sesion VALUES (1, 2, 1, '2026-11-02', 1, 45, 4, 'bien', 90);
INSERT INTO serie_realizada VALUES (1, 1, 1, 1, 40.0, 10, 2), (2, 1, 1, 2, 40.0, 9, 1);
"""


def _crear_base_vieja(ruta) -> None:
    conn = sqlite3.connect(ruta)
    conn.executescript(ESQUEMA_VIEJO)
    conn.commit()
    conn.close()


def _columnas(conn, tabla) -> dict[str, bool]:
    return {fila[1]: bool(fila[3]) for fila in conn.execute(f"PRAGMA table_info({tabla})")}


def test_migra_esquema_viejo_conservando_datos(tmp_path):
    ruta = tmp_path / "gym.db"
    _crear_base_vieja(ruta)
    engine = create_engine(f"sqlite:///{ruta}")

    crear_tablas(engine)

    conn = sqlite3.connect(ruta)
    sesion = _columnas(conn, "sesion")
    serie = _columnas(conn, "serie_realizada")
    assert sesion["dia_id"] is False and "titulo" in sesion  # dia_id ahora es opcional
    assert serie["ejercicio_prescrito_id"] is False and "ejercicio_id" in serie and "rpe" in serie
    # Datos intactos
    assert conn.execute("SELECT id, dia_id, xp_ganado, notas FROM sesion").fetchall() == [(1, 1, 90, "bien")]
    assert conn.execute("SELECT numero_serie, peso_kg, reps, rir_real FROM serie_realizada ORDER BY id").fetchall() == [
        (1, 40.0, 10, 2),
        (2, 40.0, 9, 1),
    ]
    # Claves foráneas apuntando a las tablas definitivas (no a la temporal) y sin filas huérfanas
    destinos = {fila[2] for fila in conn.execute("PRAGMA foreign_key_list(serie_realizada)")}
    assert destinos == {"sesion", "ejercicio_prescrito", "ejercicio"}
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    indices = {fila[0] for fila in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"ix_sesion_usuario_id", "ix_serie_realizada_ejercicio_id"} <= indices
    # Catálogo sembrado
    assert conn.execute("SELECT COUNT(*) FROM ejercicio").fetchone()[0] > 50
    conn.close()

    # Copia de seguridad hecha antes de migrar, con el esquema viejo
    respaldos = list(tmp_path.glob("gym.db.bak-*"))
    assert len(respaldos) == 1
    viejo = sqlite3.connect(respaldos[0])
    assert _columnas(viejo, "sesion")["dia_id"] is True
    assert viejo.execute("SELECT COUNT(*) FROM serie_realizada").fetchone()[0] == 2
    viejo.close()

    # Segunda vez: nada que hacer y no crea otro respaldo
    assert migrar(engine) == []
    assert len(list(tmp_path.glob("gym.db.bak-*"))) == 1
    engine.dispose()


def test_base_nueva_no_migra_ni_respalda(tmp_path):
    ruta = tmp_path / "nueva.db"
    engine = create_engine(f"sqlite:///{ruta}")
    crear_tablas(engine)
    assert migrar(engine) == []
    assert list(tmp_path.glob("*.bak-*")) == []
    engine.dispose()
