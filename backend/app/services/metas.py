"""Cálculo del progreso de metas a partir de los registros."""

from datetime import date

from sqlalchemy import func
from sqlmodel import Session, col, select

from app.models import Ejercicio, EjercicioPrescrito, Meta, SerieRealizada, Sesion, TipoMeta


def normalizar_ejercicio(nombre: str) -> str:
    return " ".join(nombre.strip().lower().split())


def sesiones_completadas(session: Session, usuario_id: int) -> int:
    return session.exec(
        select(func.count())
        .select_from(Sesion)
        .where(Sesion.usuario_id == usuario_id, col(Sesion.completada).is_(True))
    ).one()


def series_con_nombre(
    session: Session, usuario_id: int, *, excluir_sesion_id: int | None = None
) -> list[tuple[int, date, str, SerieRealizada]]:
    """(sesion_id, fecha, nombre_ejercicio, serie) de las sesiones completadas, más reciente primero.

    El nombre sale del ejercicio prescrito (programa) o del catálogo (sesión libre): así el historial,
    los PR y la "última vez" funcionan igual en ambos modos, comparando por nombre normalizado.
    """
    nombre = func.coalesce(EjercicioPrescrito.nombre, Ejercicio.nombre, "")
    consulta = (
        select(Sesion.id, Sesion.fecha, nombre, SerieRealizada)
        .select_from(SerieRealizada)
        .join(Sesion, col(Sesion.id) == SerieRealizada.sesion_id)
        .outerjoin(EjercicioPrescrito, col(EjercicioPrescrito.id) == SerieRealizada.ejercicio_prescrito_id)
        .outerjoin(Ejercicio, col(Ejercicio.id) == SerieRealizada.ejercicio_id)
        .where(Sesion.usuario_id == usuario_id, col(Sesion.completada).is_(True))
        .order_by(col(Sesion.fecha).desc(), col(Sesion.id).desc(), col(SerieRealizada.numero_serie))
    )
    if excluir_sesion_id is not None:
        consulta = consulta.where(Sesion.id != excluir_sesion_id)
    return [tuple(f) for f in session.exec(consulta).all()]  # type: ignore[misc]


def peso_maximo_ejercicio(
    session: Session,
    usuario_id: int,
    ejercicio: str,
    excluir_sesion_id: int | None = None,
) -> float | None:
    """Peso máximo registrado en sesiones completadas para un ejercicio (por nombre normalizado)."""
    objetivo = normalizar_ejercicio(ejercicio)
    pesos = [
        serie.peso_kg
        for _, _, nombre, serie in series_con_nombre(session, usuario_id, excluir_sesion_id=excluir_sesion_id)
        if serie.peso_kg is not None and normalizar_ejercicio(nombre) == objetivo
    ]
    return max(pesos) if pesos else None


def calcular_valor_meta(session: Session, meta: Meta) -> float:
    if meta.tipo == TipoMeta.sesiones_totales:
        return float(sesiones_completadas(session, meta.usuario_id))
    if meta.tipo == TipoMeta.peso_ejercicio and meta.ejercicio:
        return peso_maximo_ejercicio(session, meta.usuario_id, meta.ejercicio) or 0.0
    return 0.0


def recalcular_metas(session: Session, usuario_id: int) -> list[Meta]:
    """Actualiza valor_actual y cumplida. Una meta cumplida no vuelve atrás."""
    metas = session.exec(select(Meta).where(Meta.usuario_id == usuario_id)).all()
    for meta in metas:
        meta.valor_actual = calcular_valor_meta(session, meta)
        if meta.valor_actual >= meta.valor_objetivo:
            meta.cumplida = True
        session.add(meta)
    session.commit()
    for meta in metas:
        session.refresh(meta)
    return list(metas)
