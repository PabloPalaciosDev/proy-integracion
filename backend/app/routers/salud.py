"""Datos de salud: perfil, registros diarios y resumen.

- Cada persona solo escribe lo suyo. El admin (entrenador) puede LEER con ?usuario_id= y cada lectura queda
  en el registro de seguridad.
- Los campos de texto libre se guardan cifrados (app/cifrado.py).
"""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlmodel import select

from app import seguridad
from app.auth import SessionDep, UsuarioDep, resolver_usuario_objetivo
from app.cifrado import cifrar, descifrar
from app.config import hoy
from app.models import PerfilSalud, RegistroSalud, Usuario
from app.schemas import PerfilSaludIn, PerfilSaludOut, RegistroSaludIn, RegistroSaludOut, ResumenSaludOut
from app.services import salud as calc

router = APIRouter(prefix="/salud", tags=["salud"])

UsuarioIdQuery = Query(default=None, description="Solo admin: consultar a otro usuario")


def _objetivo(request: Request, usuario: Usuario, usuario_id: int | None, session, recurso: str) -> Usuario:
    objetivo = resolver_usuario_objetivo(usuario, usuario_id, session)
    if objetivo.id != usuario.id:
        seguridad.evento("salud.lectura_admin", admin_id=usuario.id, objetivo_id=objetivo.id, recurso=recurso)
    return objetivo


def _perfil_out(p: PerfilSalud | None) -> PerfilSaludOut:
    if p is None:
        return PerfilSaludOut()
    return PerfilSaludOut(
        altura_cm=p.altura_cm,
        objetivo=p.objetivo,
        lesiones=descifrar(p.lesiones),
        alergias=descifrar(p.alergias),
        condiciones=descifrar(p.condiciones),
    )


def _registro_out(r: RegistroSalud) -> RegistroSaludOut:
    out = RegistroSaludOut.model_validate(r)
    out.notas = descifrar(r.notas)
    return out


@router.get("/perfil", response_model=PerfilSaludOut, summary="Perfil de salud")
def get_perfil(
    request: Request, session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery
) -> PerfilSaludOut:
    objetivo = _objetivo(request, usuario, usuario_id, session, "perfil")
    return _perfil_out(session.get(PerfilSalud, objetivo.id))


@router.put("/perfil", response_model=PerfilSaludOut, summary="Guardar mi perfil de salud")
def put_perfil(datos: PerfilSaludIn, session: SessionDep, usuario: UsuarioDep) -> PerfilSaludOut:
    perfil = session.get(PerfilSalud, usuario.id) or PerfilSalud(usuario_id=usuario.id)  # type: ignore[arg-type]
    perfil.altura_cm = datos.altura_cm
    perfil.objetivo = datos.objetivo.strip() if datos.objetivo else None
    perfil.lesiones = cifrar(datos.lesiones.strip() if datos.lesiones else None)
    perfil.alergias = cifrar(datos.alergias.strip() if datos.alergias else None)
    perfil.condiciones = cifrar(datos.condiciones.strip() if datos.condiciones else None)
    session.add(perfil)
    session.commit()
    session.refresh(perfil)
    seguridad.evento("salud.perfil_guardado", usuario_id=usuario.id)
    return _perfil_out(perfil)


@router.get("/registros", response_model=list[RegistroSaludOut], summary="Registros de salud (más recientes primero)")
def get_registros(
    request: Request,
    session: SessionDep,
    usuario: UsuarioDep,
    usuario_id: int | None = UsuarioIdQuery,
    dias: int = Query(default=90, ge=1, le=730),
) -> list[RegistroSaludOut]:
    objetivo = _objetivo(request, usuario, usuario_id, session, "registros")
    desde = hoy() - timedelta(days=dias)
    filas = session.exec(
        select(RegistroSalud)
        .where(RegistroSalud.usuario_id == objetivo.id, RegistroSalud.fecha >= desde)
        .order_by(RegistroSalud.fecha.desc())  # type: ignore[attr-defined]
    ).all()
    return [_registro_out(r) for r in filas]


@router.post(
    "/registros",
    response_model=RegistroSaludOut,
    status_code=status.HTTP_201_CREATED,
    summary="Guardar el registro de un día (crea o reemplaza)",
)
def post_registro(datos: RegistroSaludIn, session: SessionDep, usuario: UsuarioDep) -> RegistroSaludOut:
    if datos.fecha > hoy():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La fecha no puede ser futura")
    registro = session.exec(
        select(RegistroSalud).where(RegistroSalud.usuario_id == usuario.id, RegistroSalud.fecha == datos.fecha)
    ).first() or RegistroSalud(usuario_id=usuario.id, fecha=datos.fecha)  # type: ignore[arg-type]
    for campo in ("peso_kg", "cintura_cm", "fc_reposo", "horas_sueno", "agua_ml", "energia", "dolor"):
        setattr(registro, campo, getattr(datos, campo))
    registro.notas = cifrar(datos.notas.strip() if datos.notas else None)
    session.add(registro)
    session.commit()
    session.refresh(registro)
    return _registro_out(registro)


@router.delete("/registros/{registro_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Borrar mi registro")
def delete_registro(registro_id: int, session: SessionDep, usuario: UsuarioDep) -> None:
    registro = session.get(RegistroSalud, registro_id)
    # Mismo 404 exista o no: no se revela qué ids existen. Ni el admin borra datos ajenos.
    if registro is None or registro.usuario_id != usuario.id:
        seguridad.evento("acceso.denegado", usuario_id=usuario.id, recurso="registro_salud", rol=usuario.rol.value)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Registro no encontrado")
    session.delete(registro)
    session.commit()


@router.get("/resumen", response_model=ResumenSaludOut, summary="IMC, tendencias y promedios de 7 días")
def get_resumen(
    request: Request, session: SessionDep, usuario: UsuarioDep, usuario_id: int | None = UsuarioIdQuery
) -> ResumenSaludOut:
    objetivo = _objetivo(request, usuario, usuario_id, session, "resumen")
    perfil = session.get(PerfilSalud, objetivo.id)
    filas = session.exec(
        select(RegistroSalud)
        .where(RegistroSalud.usuario_id == objetivo.id, RegistroSalud.fecha >= hoy() - timedelta(days=30))
        .order_by(RegistroSalud.fecha)  # type: ignore[arg-type]
    ).all()
    con_peso = [r.peso_kg for r in filas if r.peso_kg is not None]
    peso_actual = con_peso[-1] if con_peso else None
    ultimos = [r for r in filas if r.fecha > hoy() - timedelta(days=7)]
    imc = calc.imc(peso_actual, perfil.altura_cm if perfil else None)
    ultimo = filas[-1] if filas else None
    return ResumenSaludOut(
        imc=imc,
        categoria_imc=calc.categoria_imc(imc),
        peso_actual=peso_actual,
        tendencia_peso=calc.tendencia(con_peso),
        sueno_promedio_7d=calc.promedio([r.horas_sueno for r in ultimos]),
        agua_promedio_7d=calc.promedio([r.agua_ml for r in ultimos]),
        fc_reposo_promedio_7d=calc.promedio([r.fc_reposo for r in ultimos]),
        registros_7d=len(ultimos),
        aviso=calc.aviso_descanso(ultimo.horas_sueno, ultimo.dolor) if ultimo and ultimo.fecha == hoy() else None,
    )
