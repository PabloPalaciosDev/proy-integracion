"""Catálogo de ejercicios por grupo muscular y canción del día."""

from fastapi import APIRouter, Response, status
from sqlmodel import col, select

from app.auth import SessionDep, UsuarioDep
from app.config import hoy
from app.models import Ejercicio
from app.schemas import CancionOut, EjercicioCatalogoIn, EjercicioCatalogoOut
from app.services.catalogo import buscar_por_nombre
from app.services.musica import recomendacion_del_dia

router = APIRouter(tags=["catálogo"])


@router.get("/catalogo", response_model=list[EjercicioCatalogoOut], summary="Ejercicios por grupo muscular")
def listar_catalogo(session: SessionDep, _usuario: UsuarioDep) -> list[EjercicioCatalogoOut]:
    return [
        EjercicioCatalogoOut.model_validate(e)
        for e in session.exec(select(Ejercicio).order_by(col(Ejercicio.grupo), col(Ejercicio.nombre))).all()
    ]


@router.post(
    "/catalogo",
    response_model=EjercicioCatalogoOut,
    summary="Agregar un ejercicio propio (si ya existe con ese nombre, devuelve el existente)",
)
def crear_ejercicio(
    datos: EjercicioCatalogoIn, response: Response, session: SessionDep, usuario: UsuarioDep
) -> EjercicioCatalogoOut:
    nombre = " ".join(datos.nombre.split())
    existente = buscar_por_nombre(session, nombre)
    if existente:
        response.status_code = status.HTTP_200_OK
        return EjercicioCatalogoOut.model_validate(existente)
    ejercicio = Ejercicio(nombre=nombre, grupo=datos.grupo, personalizado=True, creado_por=usuario.id)
    session.add(ejercicio)
    session.commit()
    session.refresh(ejercicio)
    response.status_code = status.HTTP_201_CREATED
    return EjercicioCatalogoOut.model_validate(ejercicio)


@router.get("/musica/hoy", response_model=CancionOut, summary="Canción o playlist recomendada del día")
def cancion_del_dia(_usuario: UsuarioDep) -> CancionOut:
    fecha = hoy()
    r = recomendacion_del_dia(fecha)
    return CancionOut(fecha=fecha, artista=r.artista, titulo=r.titulo, tipo=r.tipo, url=r.url, mensaje=r.mensaje)  # type: ignore[arg-type]
