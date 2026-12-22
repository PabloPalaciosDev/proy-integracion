"""Programas, asignaciones y lista de usuarios (solo administrador para escribir)."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func
from sqlmodel import Session, col, select

from app.auth import AdminDep, SessionDep
from app.models import (
    Asignacion,
    DiaEntrenamiento,
    EjercicioPrescrito,
    Programa,
    Rol,
    SerieRealizada,
    Sesion,
    Usuario,
)
from app.schemas import (
    AsignacionIn,
    AsignacionOut,
    DiaIn,
    ProgramaIn,
    ProgramaOut,
    ProgramaResumen,
    UsuarioOut,
)
from app.services import importador
from app.services.entrenamiento import dia_out

router = APIRouter(tags=["programas"])


def _programa_out(session: Session, programa: Programa) -> ProgramaOut:
    dias = session.exec(
        select(DiaEntrenamiento)
        .where(DiaEntrenamiento.programa_id == programa.id)
        .order_by(col(DiaEntrenamiento.semana), col(DiaEntrenamiento.numero_dia))
    ).all()
    return ProgramaOut(
        id=programa.id,  # type: ignore[arg-type]
        nombre=programa.nombre,
        semanas_total=programa.semanas_total,
        creado_por=programa.creado_por,
        dias=[dia_out(session, d) for d in dias],
    )


def _get_programa(session: Session, programa_id: int) -> Programa:
    programa = session.get(Programa, programa_id)
    if programa is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Programa no encontrado")
    return programa


def _conflicto(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, msg)


def _guardar_dias(session: Session, programa: Programa, dias_in: list[DiaIn]) -> None:
    """Sincroniza días y ejercicios: actualiza los que traen id, crea los nuevos y borra los ausentes.

    No se puede borrar un día o ejercicio que ya tiene registros de entrenamiento.
    """
    existentes = {
        d.id: d for d in session.exec(select(DiaEntrenamiento).where(DiaEntrenamiento.programa_id == programa.id)).all()
    }
    ids_recibidos = {d.id for d in dias_in if d.id is not None}
    for dia_id in ids_recibidos - existentes.keys():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"El día {dia_id} no es de este programa")

    # Borrar días ausentes
    for dia_id, dia in existentes.items():
        if dia_id in ids_recibidos:
            continue
        if session.exec(select(Sesion.id).where(Sesion.dia_id == dia_id)).first():
            raise _conflicto(f"El día '{dia.nombre}' tiene sesiones registradas y no se puede borrar")
        for e in session.exec(select(EjercicioPrescrito).where(EjercicioPrescrito.dia_id == dia_id)).all():
            session.delete(e)
        session.flush()
        session.delete(dia)
    session.flush()

    # Evitar choques de (semana, numero_dia) al reordenar: mover temporalmente
    for dia_id in ids_recibidos:
        existentes[dia_id].numero_dia += 1000
        session.add(existentes[dia_id])
    session.flush()

    for d in dias_in:
        if d.id is not None:
            dia = existentes[d.id]
        else:
            dia = DiaEntrenamiento(programa_id=programa.id, semana=d.semana, numero_dia=d.numero_dia, nombre=d.nombre)  # type: ignore[arg-type]
        dia.semana = d.semana
        dia.numero_dia = d.numero_dia
        dia.nombre = d.nombre
        dia.url_playlist = str(d.url_playlist) if d.url_playlist else None
        dia.notas = d.notas
        session.add(dia)
        session.flush()

        ej_existentes = {
            e.id: e for e in session.exec(select(EjercicioPrescrito).where(EjercicioPrescrito.dia_id == dia.id)).all()
        }
        ej_recibidos = {e.id for e in d.ejercicios if e.id is not None}
        for ej_id in ej_recibidos - ej_existentes.keys():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"El ejercicio {ej_id} no es de este día")
        for ej_id, ej in ej_existentes.items():
            if ej_id in ej_recibidos:
                continue
            if session.exec(select(SerieRealizada.id).where(SerieRealizada.ejercicio_prescrito_id == ej_id)).first():
                raise _conflicto(f"El ejercicio '{ej.nombre}' tiene series registradas y no se puede borrar")
            session.delete(ej)
        for i, e in enumerate(d.ejercicios, start=1):
            ej = (
                ej_existentes[e.id]
                if e.id is not None
                else EjercicioPrescrito(
                    dia_id=dia.id, nombre=e.nombre, series=e.series, reps_min=e.reps_min, reps_max=e.reps_max
                )
            )  # type: ignore[arg-type]
            for campo in ("nombre", "series", "reps_min", "reps_max", "rir_objetivo", "descanso_seg", "notas"):
                setattr(ej, campo, getattr(e, campo))
            ej.orden = e.orden if e.orden else i
            session.add(ej)
        session.flush()


@router.get(
    "/programas/plantilla",
    summary="Descargar plantilla de importación (xlsx o csv)",
    response_class=Response,
)
def descargar_plantilla(_admin: AdminDep, formato: Literal["xlsx", "csv"] = Query(default="xlsx")) -> Response:
    if formato == "csv":
        contenido, tipo = importador.plantilla_csv(), "text/csv; charset=utf-8"
    else:
        contenido = importador.plantilla_xlsx()
        tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        content=contenido,
        media_type=tipo,
        headers={"Content-Disposition": f'attachment; filename="plantilla-programa.{formato}"'},
    )


@router.post(
    "/programas/importar",
    response_model=ProgramaIn,
    summary="Leer un programa desde Excel/CSV (no lo guarda: devuelve una vista previa)",
    responses={422: {"description": "Errores por fila: {'detail': {'errores': [...]}}"}},
)
async def importar_programa(
    _admin: AdminDep,
    archivo: Annotated[UploadFile, File(description="Archivo .xlsx o .csv con el formato de la plantilla")],
    nombre: Annotated[str, Form()] = "",
    semanas_total: Annotated[int | None, Form(ge=1, le=104)] = None,
    repetir: Annotated[bool, Form()] = False,
) -> ProgramaIn:
    contenido = await archivo.read(importador.MAX_BYTES + 1)
    nombre_archivo = archivo.filename or ""
    nombre_programa = nombre or nombre_archivo.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
    try:
        filas = importador.leer_archivo(nombre_archivo, contenido)
        return importador.interpretar_filas(filas, nombre_programa, semanas_total, repetir)
    except importador.ErrorImportacion as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"errores": e.errores}) from None


@router.get("/programas", response_model=list[ProgramaResumen], summary="Listar programas")
def listar_programas(session: SessionDep, _admin: AdminDep) -> list[ProgramaResumen]:
    conteos = dict(
        session.exec(select(DiaEntrenamiento.programa_id, func.count()).group_by(DiaEntrenamiento.programa_id)).all()
    )
    return [
        ProgramaResumen(
            id=p.id,  # type: ignore[arg-type]
            nombre=p.nombre,
            semanas_total=p.semanas_total,
            creado_por=p.creado_por,
            num_dias=conteos.get(p.id, 0),
        )
        for p in session.exec(select(Programa).order_by(col(Programa.id).desc())).all()
    ]


@router.post(
    "/programas",
    response_model=ProgramaOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crear programa con días y ejercicios",
)
def crear_programa(datos: ProgramaIn, session: SessionDep, admin: AdminDep) -> ProgramaOut:
    if any(d.id is not None for d in datos.dias):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Un programa nuevo no puede traer ids de días")
    programa = Programa(nombre=datos.nombre, semanas_total=datos.semanas_total, creado_por=admin.id)  # type: ignore[arg-type]
    session.add(programa)
    session.flush()
    _guardar_dias(session, programa, datos.dias)
    session.commit()
    session.refresh(programa)
    return _programa_out(session, programa)


@router.get("/programas/{programa_id}", response_model=ProgramaOut, summary="Ver programa completo")
def ver_programa(programa_id: int, session: SessionDep, _admin: AdminDep) -> ProgramaOut:
    return _programa_out(session, _get_programa(session, programa_id))


@router.put("/programas/{programa_id}", response_model=ProgramaOut, summary="Reemplazar programa")
def editar_programa(programa_id: int, datos: ProgramaIn, session: SessionDep, _admin: AdminDep) -> ProgramaOut:
    programa = _get_programa(session, programa_id)
    programa.nombre = datos.nombre
    programa.semanas_total = datos.semanas_total
    session.add(programa)
    _guardar_dias(session, programa, datos.dias)
    session.commit()
    session.refresh(programa)
    return _programa_out(session, programa)


@router.delete("/programas/{programa_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Borrar programa")
def borrar_programa(programa_id: int, session: SessionDep, _admin: AdminDep) -> None:
    programa = _get_programa(session, programa_id)
    dias = session.exec(select(DiaEntrenamiento).where(DiaEntrenamiento.programa_id == programa_id)).all()
    dia_ids = [d.id for d in dias]
    if dia_ids and session.exec(select(Sesion.id).where(col(Sesion.dia_id).in_(dia_ids))).first():
        raise _conflicto("El programa tiene sesiones registradas; no se puede borrar")
    for e in session.exec(select(EjercicioPrescrito).where(col(EjercicioPrescrito.dia_id).in_(dia_ids))).all():
        session.delete(e)
    session.flush()
    for d in dias:
        session.delete(d)
    for a in session.exec(select(Asignacion).where(Asignacion.programa_id == programa_id)).all():
        session.delete(a)
    session.flush()
    session.delete(programa)
    session.commit()


@router.post(
    "/asignaciones",
    response_model=AsignacionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Asignar programa a una atleta (desactiva la asignación anterior)",
)
def asignar(datos: AsignacionIn, session: SessionDep, _admin: AdminDep) -> AsignacionOut:
    _get_programa(session, datos.programa_id)
    if session.get(Usuario, datos.usuario_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    for a in session.exec(
        select(Asignacion).where(Asignacion.usuario_id == datos.usuario_id, col(Asignacion.activo).is_(True))
    ).all():
        a.activo = False
        session.add(a)
    asig = Asignacion(**datos.model_dump(), activo=True)
    session.add(asig)
    session.commit()
    session.refresh(asig)
    return AsignacionOut.model_validate(asig)


@router.get("/asignaciones", response_model=list[AsignacionOut], summary="Listar asignaciones")
def listar_asignaciones(session: SessionDep, _admin: AdminDep) -> list[AsignacionOut]:
    return [
        AsignacionOut.model_validate(a)
        for a in session.exec(select(Asignacion).order_by(col(Asignacion.id).desc())).all()
    ]


@router.get("/usuarios", response_model=list[UsuarioOut], summary="Listar atletas")
def listar_usuarios(session: SessionDep, _admin: AdminDep) -> list[UsuarioOut]:
    return [UsuarioOut.model_validate(u) for u in session.exec(select(Usuario).where(Usuario.rol == Rol.atleta)).all()]
