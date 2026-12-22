"""Día de hoy y registro de sesiones."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlmodel import Session, col, select

from app.auth import SessionDep, UsuarioDep, resolver_usuario_objetivo
from app.config import hoy
from app.models import DiaEntrenamiento, Ejercicio, EjercicioPrescrito, SerieRealizada, Sesion, Usuario
from app.schemas import FinalizarIn, FinalizarOut, HoyOut, SerieIn, SesionCrearIn, SesionLibreIn, SesionOut
from app.services.catalogo import titulo_para_grupos
from app.services.entrenamiento import (
    asignacion_activa,
    calcular_hoy,
    finalizar_sesion,
    sesion_libre_en_curso,
    sesion_out,
)

router = APIRouter(tags=["sesiones"])


def _sesion_propia(session: Session, sesion_id: int, usuario: Usuario) -> Sesion:
    sesion = session.get(Sesion, sesion_id)
    if sesion is None or sesion.usuario_id != usuario.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sesión no encontrada")
    return sesion


@router.get("/hoy", response_model=HoyOut, summary="Día de entrenamiento actual")
def get_hoy(
    session: SessionDep,
    usuario: UsuarioDep,
    dia_id: int | None = Query(default=None, description="Elegir otro día de la semana actual"),
    usuario_id: int | None = Query(default=None, description="Solo admin: ver el día de otra persona"),
) -> HoyOut:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    return calcular_hoy(session, objetivo.id, dia_id=dia_id)  # type: ignore[arg-type]


@router.post("/sesiones", response_model=SesionOut, summary="Empezar (o retomar) la sesión de un día")
def crear_sesion(datos: SesionCrearIn, response: Response, session: SessionDep, usuario: UsuarioDep) -> SesionOut:
    dia = session.get(DiaEntrenamiento, datos.dia_id)
    asig = asignacion_activa(session, usuario.id)  # type: ignore[arg-type]
    if dia is None or asig is None or dia.programa_id != asig.programa_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese día no está en tu programa activo")
    existente = session.exec(
        select(Sesion)
        .where(Sesion.usuario_id == usuario.id, Sesion.dia_id == dia.id, col(Sesion.completada).is_(False))
        .order_by(col(Sesion.id).desc())
    ).first()
    if existente:
        response.status_code = status.HTTP_200_OK
        return sesion_out(session, existente)
    sesion = Sesion(usuario_id=usuario.id, dia_id=dia.id, fecha=datos.fecha or hoy())  # type: ignore[arg-type]
    session.add(sesion)
    session.commit()
    session.refresh(sesion)
    response.status_code = status.HTTP_201_CREATED
    return sesion_out(session, sesion)


@router.post(
    "/sesiones/libre",
    response_model=SesionOut,
    summary="Empezar (o retomar) un entrenamiento libre, sin programa",
)
def crear_sesion_libre(datos: SesionLibreIn, response: Response, session: SessionDep, usuario: UsuarioDep) -> SesionOut:
    existente = sesion_libre_en_curso(session, usuario.id)  # type: ignore[arg-type]
    if existente:
        response.status_code = status.HTTP_200_OK
        return sesion_out(session, existente)
    titulo = (datos.titulo or "").strip() or titulo_para_grupos(datos.grupos)
    sesion = Sesion(usuario_id=usuario.id, dia_id=None, titulo=titulo, fecha=datos.fecha or hoy())  # type: ignore[arg-type]
    session.add(sesion)
    session.commit()
    session.refresh(sesion)
    response.status_code = status.HTTP_201_CREATED
    return sesion_out(session, sesion)


@router.delete(
    "/sesiones/{sesion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Descartar una sesión sin terminar (y sus series)",
)
def descartar_sesion(sesion_id: int, session: SessionDep, usuario: UsuarioDep) -> None:
    sesion = _sesion_propia(session, sesion_id, usuario)
    if sesion.completada:
        raise HTTPException(status.HTTP_409_CONFLICT, "No se puede descartar una sesión terminada")
    for s in session.exec(select(SerieRealizada).where(SerieRealizada.sesion_id == sesion.id)).all():
        session.delete(s)
    session.flush()
    session.delete(sesion)
    session.commit()


@router.put("/sesiones/{sesion_id}/series", response_model=SesionOut, summary="Guardar series de la sesión")
def guardar_series(sesion_id: int, series: list[SerieIn], session: SessionDep, usuario: UsuarioDep) -> SesionOut:
    """Inserta o actualiza cada serie por (ejercicio, número). Una serie con todo vacío se elimina.

    Sesión de programa: series con `ejercicio_prescrito_id` (hasta las series prescritas).
    Sesión libre: series con `ejercicio_id` del catálogo (hasta 20 por ejercicio).
    """
    sesion = _sesion_propia(session, sesion_id, usuario)
    if sesion.completada:
        raise HTTPException(status.HTTP_409_CONFLICT, "La sesión ya está terminada")
    libre = sesion.dia_id is None
    prescritos = (
        {}
        if libre
        else {
            e.id: e
            for e in session.exec(select(EjercicioPrescrito).where(EjercicioPrescrito.dia_id == sesion.dia_id)).all()
        }
    )
    actuales: dict[tuple[str, int | None, int], SerieRealizada] = {}
    for fila in session.exec(select(SerieRealizada).where(SerieRealizada.sesion_id == sesion.id)).all():
        if fila.ejercicio_prescrito_id is not None:
            actuales[("p", fila.ejercicio_prescrito_id, fila.numero_serie)] = fila
        else:
            actuales[("c", fila.ejercicio_id, fila.numero_serie)] = fila

    for s in series:
        if libre:
            if s.ejercicio_id is None or session.get(Ejercicio, s.ejercicio_id) is None:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST, "En un entrenamiento libre elige ejercicios del catálogo"
                )
            clave: tuple[str, int | None, int] = ("c", s.ejercicio_id, s.numero_serie)
        else:
            ej = prescritos.get(s.ejercicio_prescrito_id)
            if ej is None:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ese ejercicio no es de este día")
            if s.numero_serie > ej.series:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, f"'{ej.nombre}' tiene {ej.series} series prescritas")
            clave = ("p", s.ejercicio_prescrito_id, s.numero_serie)
        fila = actuales.get(clave)
        if s.vacia:
            if fila is not None:
                session.delete(fila)
                del actuales[clave]
            continue
        if fila is None:
            fila = SerieRealizada(sesion_id=sesion.id, **s.model_dump())  # type: ignore[arg-type]
            actuales[clave] = fila
        else:
            fila.peso_kg, fila.reps, fila.rir_real, fila.rpe = s.peso_kg, s.reps, s.rir_real, s.rpe
        session.add(fila)
    session.commit()
    return sesion_out(session, sesion)


@router.post(
    "/sesiones/{sesion_id}/finalizar",
    response_model=FinalizarOut,
    summary="Terminar sesión: calcula XP, racha, logros y metas",
)
def finalizar(sesion_id: int, datos: FinalizarIn, session: SessionDep, usuario: UsuarioDep) -> FinalizarOut:
    return finalizar_sesion(session, _sesion_propia(session, sesion_id, usuario), datos)


@router.get("/sesiones", response_model=list[SesionOut], summary="Historial de sesiones")
def listar_sesiones(
    session: SessionDep,
    usuario: UsuarioDep,
    desde: date | None = None,
    hasta: date | None = None,
    solo_completadas: bool = True,
    usuario_id: int | None = Query(default=None, description="Solo admin"),
) -> list[SesionOut]:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    consulta = select(Sesion).where(Sesion.usuario_id == objetivo.id)
    if desde:
        consulta = consulta.where(Sesion.fecha >= desde)
    if hasta:
        consulta = consulta.where(Sesion.fecha <= hasta)
    if solo_completadas:
        consulta = consulta.where(col(Sesion.completada).is_(True))
    consulta = consulta.order_by(col(Sesion.fecha).desc(), col(Sesion.id).desc())
    return [sesion_out(session, s) for s in session.exec(consulta).all()]
