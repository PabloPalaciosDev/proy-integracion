"""Progreso, logros, metas e historial por ejercicio."""

from collections import defaultdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.auth import SessionDep, UsuarioDep, resolver_usuario_objetivo
from app.models import Meta, Rol, SerieRealizada
from app.schemas import (
    HistorialEjercicioOut,
    LogroOut,
    MetaIn,
    MetaOut,
    MetaPatch,
    ProgresoOut,
    PuntoHistorial,
    UltimaVezOut,
)
from app.services.entrenamiento import logros_out, progreso_out, ultima_vez
from app.services.metas import calcular_valor_meta, normalizar_ejercicio, recalcular_metas, series_con_nombre

router = APIRouter(tags=["progreso"])

UsuarioIdQuery = Query(default=None, description="Solo admin: consultar a otro usuario")


@router.get("/progreso", response_model=ProgresoOut, summary="XP, nivel y racha")
def get_progreso(session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery) -> ProgresoOut:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    return progreso_out(session, objetivo.id)  # type: ignore[arg-type]


@router.get("/logros", response_model=list[LogroOut], summary="Logros bloqueados y desbloqueados")
def get_logros(session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery) -> list[LogroOut]:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    return logros_out(session, objetivo.id)  # type: ignore[arg-type]


@router.get("/metas", response_model=list[MetaOut], summary="Metas con progreso recalculado")
def get_metas(session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery) -> list[MetaOut]:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    return [MetaOut.model_validate(m) for m in recalcular_metas(session, objetivo.id)]  # type: ignore[arg-type]


@router.post("/metas", response_model=MetaOut, status_code=status.HTTP_201_CREATED, summary="Crear meta")
def crear_meta(datos: MetaIn, session: SessionDep, usuario: UsuarioDep) -> MetaOut:
    objetivo = resolver_usuario_objetivo(usuario, datos.usuario_id, session)
    meta = Meta(
        usuario_id=objetivo.id,  # type: ignore[arg-type]
        descripcion=datos.descripcion,
        tipo=datos.tipo,
        ejercicio=datos.ejercicio.strip() if datos.ejercicio else None,
        valor_objetivo=datos.valor_objetivo,
        fecha_limite=datos.fecha_limite,
    )
    meta.valor_actual = calcular_valor_meta(session, meta)
    meta.cumplida = meta.valor_actual >= meta.valor_objetivo
    session.add(meta)
    session.commit()
    session.refresh(meta)
    return MetaOut.model_validate(meta)


@router.patch("/metas/{meta_id}", response_model=MetaOut, summary="Editar meta")
def editar_meta(meta_id: int, datos: MetaPatch, session: SessionDep, usuario: UsuarioDep) -> MetaOut:
    meta = session.get(Meta, meta_id)
    if meta is None or (meta.usuario_id != usuario.id and usuario.rol != Rol.admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meta no encontrada")
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(meta, campo, valor)
    meta.valor_actual = calcular_valor_meta(session, meta)
    if meta.valor_actual >= meta.valor_objetivo:
        meta.cumplida = True
    session.add(meta)
    session.commit()
    session.refresh(meta)
    return MetaOut.model_validate(meta)


@router.get("/ejercicios", response_model=list[str], summary="Ejercicios con registros")
def listar_ejercicios(session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery) -> list[str]:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    vistos: dict[str, str] = {}
    for _, _, nombre, _ in series_con_nombre(session, objetivo.id):  # type: ignore[arg-type]
        if nombre:
            vistos.setdefault(normalizar_ejercicio(nombre), nombre.strip())
    return sorted(vistos.values(), key=str.lower)


@router.get(
    "/ejercicios/ultima-vez",
    response_model=list[UltimaVezOut],
    summary="Qué hizo la última vez en cada ejercicio (peso, reps, RIR y RPE por serie)",
)
def get_ultima_vez(
    session: SessionDep,
    usuario: UsuarioDep,
    nombres: Annotated[list[str], Query(description="Nombres de ejercicio; repetir el parámetro")] = [],  # noqa: B006
    excluir_sesion: int | None = Query(default=None, description="No mirar esta sesión (la que está en curso)"),
    usuario_id: int | None = UsuarioIdQuery,
) -> list[UltimaVezOut]:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    return ultima_vez(session, objetivo.id, nombres[:50], excluir_sesion)  # type: ignore[arg-type]


@router.get(
    "/ejercicios/{nombre}/historial",
    response_model=HistorialEjercicioOut,
    summary="Historial de peso de un ejercicio (por sesión)",
)
def historial_ejercicio(
    nombre: str, session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery
) -> HistorialEjercicioOut:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    buscado = normalizar_ejercicio(nombre)
    por_sesion: dict[tuple[date, int], list[SerieRealizada]] = defaultdict(list)
    for sesion_id, fecha, nombre_ej, serie in reversed(series_con_nombre(session, objetivo.id)):  # type: ignore[arg-type]
        if normalizar_ejercicio(nombre_ej) == buscado:
            por_sesion[(fecha, sesion_id)].append(serie)
    puntos: list[PuntoHistorial] = []
    for (fecha, sesion_id), series in por_sesion.items():
        con_peso = [s for s in series if s.peso_kg is not None and s.reps]
        mejor = max(con_peso, key=lambda s: (s.peso_kg, s.reps), default=None)
        puntos.append(
            PuntoHistorial(
                fecha=fecha,
                sesion_id=sesion_id,
                peso_max=mejor.peso_kg if mejor else None,
                reps_max_peso=mejor.reps if mejor else None,
                volumen=round(sum((s.peso_kg or 0) * (s.reps or 0) for s in series), 1),
            )
        )
    return HistorialEjercicioOut(ejercicio=nombre, puntos=puntos)
