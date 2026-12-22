"""Orquestación: día actual, armado de sesiones y finalización con gamificación."""

from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, col, select

from app.config import hoy
from app.models import (
    Asignacion,
    DiaEntrenamiento,
    Ejercicio,
    EjercicioPrescrito,
    Logro,
    LogroUsuario,
    Programa,
    ProgresoUsuario,
    SerieRealizada,
    Sesion,
)
from app.schemas import (
    DesgloseXPOut,
    DiaOut,
    DiaSemanaOut,
    EjercicioOut,
    FinalizarIn,
    FinalizarOut,
    HoyOut,
    LogroOut,
    NivelOut,
    ProgresoOut,
    SerieAnterior,
    SerieOut,
    SesionOut,
    UltimaVezOut,
)
from app.services import logros as svc_logros
from app.services import metas as svc_metas
from app.services import rachas as svc_rachas
from app.services import xp as svc_xp

# ---------- Consultas comunes ----------


def asignacion_activa(session: Session, usuario_id: int) -> Asignacion | None:
    return session.exec(
        select(Asignacion)
        .where(Asignacion.usuario_id == usuario_id, col(Asignacion.activo).is_(True))
        .order_by(col(Asignacion.id).desc())
    ).first()


def ejercicios_de_dia(session: Session, dia_id: int) -> list[EjercicioPrescrito]:
    return list(
        session.exec(
            select(EjercicioPrescrito)
            .where(EjercicioPrescrito.dia_id == dia_id)
            .order_by(col(EjercicioPrescrito.orden), col(EjercicioPrescrito.id))
        ).all()
    )


def dias_de_semana(session: Session, programa_id: int, semana: int) -> list[DiaEntrenamiento]:
    return list(
        session.exec(
            select(DiaEntrenamiento)
            .where(DiaEntrenamiento.programa_id == programa_id, DiaEntrenamiento.semana == semana)
            .order_by(col(DiaEntrenamiento.numero_dia))
        ).all()
    )


def dia_out(session: Session, dia: DiaEntrenamiento) -> DiaOut:
    return DiaOut(
        id=dia.id,  # type: ignore[arg-type]
        semana=dia.semana,
        numero_dia=dia.numero_dia,
        nombre=dia.nombre,
        url_playlist=dia.url_playlist,
        notas=dia.notas,
        ejercicios=[EjercicioOut.model_validate(e) for e in ejercicios_de_dia(session, dia.id)],  # type: ignore[arg-type]
    )


def series_de_sesion(session: Session, sesion_id: int) -> list[SerieRealizada]:
    return list(
        session.exec(
            select(SerieRealizada)
            .where(SerieRealizada.sesion_id == sesion_id)
            .order_by(col(SerieRealizada.id))  # orden de registro = orden en que agregó los ejercicios
        ).all()
    )


def nombres_de_series(session: Session, series: list[SerieRealizada]) -> dict[int, str]:
    """Nombre del ejercicio de cada serie (id de serie -> nombre), del programa o del catálogo."""
    ids_pres = {s.ejercicio_prescrito_id for s in series if s.ejercicio_prescrito_id is not None}
    ids_cat = {s.ejercicio_id for s in series if s.ejercicio_id is not None}
    pres = (
        {
            e.id: e.nombre
            for e in session.exec(select(EjercicioPrescrito).where(col(EjercicioPrescrito.id).in_(ids_pres)))
        }
        if ids_pres
        else {}
    )
    cat = (
        {e.id: e.nombre for e in session.exec(select(Ejercicio).where(col(Ejercicio.id).in_(ids_cat)))}
        if ids_cat
        else {}
    )
    return {
        s.id: (pres.get(s.ejercicio_prescrito_id) if s.ejercicio_prescrito_id else cat.get(s.ejercicio_id)) or ""  # type: ignore[misc, arg-type]
        for s in series
    }


def sesion_out(session: Session, sesion: Sesion) -> SesionOut:
    dia = session.get(DiaEntrenamiento, sesion.dia_id) if sesion.dia_id is not None else None
    series = series_de_sesion(session, sesion.id)  # type: ignore[arg-type]
    nombres = nombres_de_series(session, series)
    return SesionOut(
        id=sesion.id,  # type: ignore[arg-type]
        usuario_id=sesion.usuario_id,
        dia_id=sesion.dia_id,
        libre=sesion.dia_id is None,
        titulo=sesion.titulo,
        dia_nombre=dia.nombre if dia else (sesion.titulo or "Entrenamiento libre"),
        semana=dia.semana if dia else 0,
        fecha=sesion.fecha,
        completada=sesion.completada,
        duracion_min=sesion.duracion_min,
        sensacion=sesion.sensacion,
        notas=sesion.notas,
        xp_ganado=sesion.xp_ganado,
        series=[SerieOut.model_validate(s).model_copy(update={"ejercicio_nombre": nombres[s.id]}) for s in series],  # type: ignore[index]
    )


def sesion_libre_en_curso(session: Session, usuario_id: int) -> Sesion | None:
    return session.exec(
        select(Sesion)
        .where(Sesion.usuario_id == usuario_id, col(Sesion.dia_id).is_(None), col(Sesion.completada).is_(False))
        .order_by(col(Sesion.id).desc())
    ).first()


def ultima_vez(
    session: Session, usuario_id: int, nombres: list[str], excluir_sesion_id: int | None = None
) -> list[UltimaVezOut]:
    """Series de la sesión completada más reciente en la que hizo cada ejercicio (por nombre)."""
    buscados = {svc_metas.normalizar_ejercicio(n): n for n in nombres if n.strip()}
    encontrados: dict[str, UltimaVezOut] = {}
    for sesion_id, fecha, nombre, serie in svc_metas.series_con_nombre(
        session, usuario_id, excluir_sesion_id=excluir_sesion_id
    ):
        clave = svc_metas.normalizar_ejercicio(nombre)
        if clave not in buscados:
            continue
        actual = encontrados.get(clave)
        if actual is None:
            actual = encontrados[clave] = UltimaVezOut(
                ejercicio=buscados[clave], fecha=fecha, sesion_id=sesion_id, series=[]
            )
        elif actual.sesion_id != sesion_id:
            continue  # ya tenemos la sesión más reciente de este ejercicio
        if serie.reps is None and serie.peso_kg is None:
            continue
        actual.series.append(
            SerieAnterior(
                numero_serie=serie.numero_serie,
                peso_kg=serie.peso_kg,
                reps=serie.reps,
                rir_real=serie.rir_real,
                rpe=serie.rpe,
            )
        )
    for u in encontrados.values():
        u.series.sort(key=lambda x: x.numero_serie)
    return [encontrados[k] for k in buscados if k in encontrados]


def dias_completados_en_rango(
    session: Session, usuario_id: int, dia_ids: list[int], desde: date, hasta: date
) -> set[int]:
    if not dia_ids:
        return set()
    filas = session.exec(
        select(Sesion.dia_id).where(
            Sesion.usuario_id == usuario_id,
            col(Sesion.completada).is_(True),
            col(Sesion.dia_id).in_(dia_ids),
            Sesion.fecha >= desde,
            Sesion.fecha <= hasta,
        )
    ).all()
    return set(filas)


def sesiones_completadas_en_rango(session: Session, usuario_id: int, desde: date, hasta: date) -> int:
    """Todas las sesiones completadas en el rango: las del programa y las libres cuentan igual."""
    return session.exec(
        select(func.count())
        .select_from(Sesion)
        .where(
            Sesion.usuario_id == usuario_id,
            col(Sesion.completada).is_(True),
            Sesion.fecha >= desde,
            Sesion.fecha <= hasta,
        )
    ).one()


# ---------- Hoy ----------


def calcular_hoy(session: Session, usuario_id: int, fecha: date | None = None, dia_id: int | None = None) -> HoyOut:
    resultado = _calcular_hoy(session, usuario_id, fecha or hoy(), dia_id)
    libre = sesion_libre_en_curso(session, usuario_id)
    if libre is not None:
        resultado.sesion_libre_en_curso = sesion_out(session, libre)
    return resultado


def _calcular_hoy(session: Session, usuario_id: int, fecha: date, dia_id: int | None) -> HoyOut:
    asig = asignacion_activa(session, usuario_id)
    if asig is None:
        # Sin programa: semana de calendario con un objetivo fijo de sesiones
        inicio, fin = svc_rachas.semana_calendario(fecha)
        return HoyOut(
            estado="sin_asignacion",
            fecha=fecha,
            inicio_semana=inicio,
            fin_semana=fin,
            sesiones_programadas=svc_rachas.SESIONES_SEMANA_LIBRE,
            sesiones_completadas_semana=sesiones_completadas_en_rango(session, usuario_id, inicio, fin),
        )
    programa = session.get(Programa, asig.programa_id)
    assert programa is not None
    base = {
        "fecha": fecha,
        "programa_id": programa.id,
        "programa_nombre": programa.nombre,
        "semanas_total": programa.semanas_total,
    }
    semana = svc_rachas.numero_semana(asig.fecha_inicio, fecha)
    if semana < 1:
        return HoyOut(estado="no_iniciado", inicio_semana=asig.fecha_inicio, **base)
    if semana > programa.semanas_total:
        return HoyOut(estado="programa_terminado", semana=semana, **base)

    inicio, fin = svc_rachas.rango_semana(asig.fecha_inicio, semana)
    dias = dias_de_semana(session, programa.id, semana)  # type: ignore[arg-type]
    completados = dias_completados_en_rango(
        session,
        usuario_id,
        [d.id for d in dias],
        inicio,
        fin,  # type: ignore[misc]
    )
    dias_semana = [
        DiaSemanaOut(id=d.id, numero_dia=d.numero_dia, nombre=d.nombre, completado=d.id in completados)  # type: ignore[arg-type]
        for d in dias
    ]
    comun = {
        **base,
        "semana": semana,
        "inicio_semana": inicio,
        "fin_semana": fin,
        "dias_semana": dias_semana,
        "sesiones_programadas": len(dias),
        "sesiones_completadas_semana": sesiones_completadas_en_rango(session, usuario_id, inicio, fin),
    }

    if dia_id is not None:
        elegido = next((d for d in dias if d.id == dia_id), None)
        if elegido is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese día no pertenece a la semana actual")
    else:
        elegido = next((d for d in dias if d.id not in completados), None)

    if elegido is None:
        return HoyOut(estado="semana_completada", **comun)

    en_curso = session.exec(
        select(Sesion)
        .where(
            Sesion.usuario_id == usuario_id,
            Sesion.dia_id == elegido.id,
            col(Sesion.completada).is_(False),
        )
        .order_by(col(Sesion.id).desc())
    ).first()
    return HoyOut(
        estado="entrenar",
        dia=dia_out(session, elegido),
        sesion_en_curso=sesion_out(session, en_curso) if en_curso else None,
        **comun,
    )


# ---------- Progreso ----------


def obtener_progreso(session: Session, usuario_id: int) -> ProgresoUsuario:
    progreso = session.get(ProgresoUsuario, usuario_id)
    if progreso is None:
        progreso = ProgresoUsuario(usuario_id=usuario_id)
        session.add(progreso)
        session.commit()
        session.refresh(progreso)
    return progreso


def inicio_semana_alineada(ultima: date, fecha: date) -> date:
    """Inicio de la semana que contiene `fecha`, alineada con el día de semana de `ultima`."""
    return ultima + timedelta(weeks=(fecha - ultima).days // 7)


def racha_actual(progreso: ProgresoUsuario, fecha: date | None = None) -> int:
    if progreso.ultima_semana_cumplida is None:
        return 0
    fecha = fecha or hoy()
    inicio = inicio_semana_alineada(progreso.ultima_semana_cumplida, fecha)
    return svc_rachas.racha_vigente(progreso.racha_semanas, progreso.ultima_semana_cumplida, inicio)


def progreso_out(session: Session, usuario_id: int) -> ProgresoOut:
    progreso = obtener_progreso(session, usuario_id)
    info = svc_xp.nivel_para_xp(progreso.xp_total)
    return ProgresoOut(
        usuario_id=usuario_id,
        xp_total=progreso.xp_total,
        nivel=NivelOut(**info.__dict__),
        racha_semanas=racha_actual(progreso),
        ultima_semana_cumplida=progreso.ultima_semana_cumplida,
        sesiones_completadas=svc_metas.sesiones_completadas(session, usuario_id),
    )


def logros_out(session: Session, usuario_id: int) -> list[LogroOut]:
    obtenidos = {
        lu.logro_id: lu.fecha
        for lu in session.exec(select(LogroUsuario).where(LogroUsuario.usuario_id == usuario_id)).all()
    }
    return [
        LogroOut(
            id=l.id,  # type: ignore[arg-type]
            codigo=l.codigo,
            nombre=l.nombre,
            descripcion=l.descripcion,
            condicion=l.condicion,
            desbloqueado=l.id in obtenidos,
            fecha=obtenidos.get(l.id),  # type: ignore[arg-type]
        )
        for l in session.exec(select(Logro).order_by(col(Logro.id))).all()
    ]


# ---------- Finalizar ----------


def _hubo_pr(session: Session, sesion: Sesion, series: list[SerieRealizada]) -> bool:
    nombres = nombres_de_series(session, series)
    max_por_ejercicio: dict[str, float] = {}
    for s in series:
        if s.peso_kg is None or s.reps in (None, 0):
            continue
        nombre = svc_metas.normalizar_ejercicio(nombres[s.id])  # type: ignore[index]
        max_por_ejercicio[nombre] = max(max_por_ejercicio.get(nombre, 0.0), s.peso_kg)
    for nombre, peso in max_por_ejercicio.items():
        previo = svc_metas.peso_maximo_ejercicio(session, sesion.usuario_id, nombre, excluir_sesion_id=sesion.id)
        if svc_logros.es_pr(peso, previo):
            return True
    return False


def finalizar_sesion(session: Session, sesion: Sesion, datos: FinalizarIn) -> FinalizarOut:
    if sesion.completada:
        raise HTTPException(status.HTTP_409_CONFLICT, "Esta sesión ya estaba terminada")

    dia = session.get(DiaEntrenamiento, sesion.dia_id) if sesion.dia_id is not None else None
    registradas = [s for s in series_de_sesion(session, sesion.id) if s.reps is not None]  # type: ignore[arg-type]

    por_ejercicio: dict[tuple[str, int | None], int] = {}
    for s in registradas:
        clave = ("p", s.ejercicio_prescrito_id) if s.ejercicio_prescrito_id is not None else ("c", s.ejercicio_id)
        por_ejercicio[clave] = por_ejercicio.get(clave, 0) + 1
    if dia is not None:
        ejercicios = ejercicios_de_dia(session, dia.id)  # type: ignore[arg-type]
        completo_todas = bool(ejercicios) and all(por_ejercicio.get(("p", e.id), 0) >= e.series for e in ejercicios)
    else:
        completo_todas = svc_xp.sesion_libre_completa(list(por_ejercicio.values()))
    peso_en_todas = bool(registradas) and all(s.peso_kg is not None for s in registradas)
    desglose = svc_xp.calcular_xp(len(registradas), completo_todas, peso_en_todas)

    hubo_pr = _hubo_pr(session, sesion, registradas)

    sesion.completada = True
    sesion.duracion_min = datos.duracion_min
    sesion.sensacion = datos.sensacion
    sesion.notas = datos.notas
    sesion.xp_ganado = desglose.total
    session.add(sesion)

    progreso = obtener_progreso(session, sesion.usuario_id)
    progreso.xp_total += desglose.total

    # Racha: con programa activo, semanas del programa; sin programa, semanas de calendario.
    # Las sesiones libres cuentan para la semana del programa igual que las programadas.
    semana_perfecta = False
    rango: tuple[date, date] | None = None
    objetivo = 0
    asig = asignacion_activa(session, sesion.usuario_id)
    if asig is not None:
        n = svc_rachas.numero_semana(asig.fecha_inicio, sesion.fecha)
        if n >= 1:
            rango = svc_rachas.rango_semana(asig.fecha_inicio, n)
            dias = dias_de_semana(session, asig.programa_id, n)
            objetivo = len(dias)
            session.flush()
            completados = dias_completados_en_rango(
                session,
                sesion.usuario_id,
                [d.id for d in dias],  # type: ignore[misc]
                *rango,
            )
            semana_perfecta = bool(dias) and all(d.id in completados for d in dias)
    else:
        rango = svc_rachas.semana_calendario(sesion.fecha)
        objetivo = svc_rachas.SESIONES_SEMANA_LIBRE
    if rango is not None:
        session.flush()
        hechas = sesiones_completadas_en_rango(session, sesion.usuario_id, *rango)
        # Aplica un posible reinicio antes de sumar
        progreso.racha_semanas = svc_rachas.racha_vigente(
            progreso.racha_semanas, progreso.ultima_semana_cumplida, rango[0]
        )
        if svc_rachas.semana_cumplida(hechas, objetivo):
            progreso.racha_semanas, progreso.ultima_semana_cumplida = svc_rachas.actualizar_racha(
                progreso.racha_semanas, progreso.ultima_semana_cumplida, rango[0]
            )
    session.add(progreso)
    session.commit()
    session.refresh(progreso)

    ctx = svc_logros.ContextoLogros(
        sesiones_completadas=svc_metas.sesiones_completadas(session, sesion.usuario_id),
        semana_perfecta=semana_perfecta,
        racha=racha_actual(progreso, sesion.fecha),
        hubo_pr=hubo_pr,
        xp_total=progreso.xp_total,
    )
    cumplidos = svc_logros.evaluar_logros(ctx)
    ya = {
        lu.logro_id
        for lu in session.exec(select(LogroUsuario).where(LogroUsuario.usuario_id == sesion.usuario_id)).all()
    }
    nuevos: list[LogroOut] = []
    for logro in session.exec(select(Logro).where(col(Logro.codigo).in_(cumplidos))).all():
        if logro.id in ya:
            continue
        session.add(LogroUsuario(usuario_id=sesion.usuario_id, logro_id=logro.id, fecha=sesion.fecha))  # type: ignore[arg-type]
        nuevos.append(
            LogroOut(
                id=logro.id,  # type: ignore[arg-type]
                codigo=logro.codigo,
                nombre=logro.nombre,
                descripcion=logro.descripcion,
                condicion=logro.condicion,
                desbloqueado=True,
                fecha=sesion.fecha,
            )
        )
    session.commit()

    svc_metas.recalcular_metas(session, sesion.usuario_id)
    session.refresh(sesion)

    return FinalizarOut(
        sesion=sesion_out(session, sesion),
        xp_ganado=desglose.total,
        desglose=DesgloseXPOut(**desglose.__dict__, total=desglose.total),
        logros_desbloqueados=nuevos,
        mensaje=svc_xp.mensaje_motivacional(),
        progreso=progreso_out(session, sesion.usuario_id),
    )
