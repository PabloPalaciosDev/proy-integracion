"""Catálogo de logros, evaluación y siembra inicial."""

from dataclasses import dataclass

from sqlmodel import Session, select

from app.models import Logro


@dataclass(frozen=True)
class DefLogro:
    codigo: str
    nombre: str
    descripcion: str
    condicion: str


CATALOGO: list[DefLogro] = [
    DefLogro("primera_sesion", "Primer paso", "Completaste tu primera sesión.", "sesiones >= 1"),
    DefLogro("sesiones_5", "Calentando motores", "Completaste 5 sesiones.", "sesiones >= 5"),
    DefLogro("sesiones_10", "Ya es hábito", "Completaste 10 sesiones.", "sesiones >= 10"),
    DefLogro(
        "semana_perfecta",
        "Semana perfecta",
        "Completaste todos los días programados de una semana.",
        "todos los días de una semana completados",
    ),
    DefLogro("racha_3", "En llamas", "Racha de 3 semanas cumplidas.", "racha >= 3"),
    DefLogro("racha_8", "Imparable", "Racha de 8 semanas cumplidas.", "racha >= 8"),
    DefLogro(
        "primer_pr",
        "Récord personal",
        "Levantaste más peso que nunca en un ejercicio.",
        "peso > máximo previo del mismo ejercicio",
    ),
    DefLogro("xp_1000", "Mil de mil", "Alcanzaste 1000 XP.", "xp_total >= 1000"),
    DefLogro("xp_5000", "Leyenda del gym", "Alcanzaste 5000 XP.", "xp_total >= 5000"),
]


@dataclass(frozen=True)
class ContextoLogros:
    sesiones_completadas: int
    semana_perfecta: bool
    racha: int
    hubo_pr: bool
    xp_total: int


def evaluar_logros(ctx: ContextoLogros) -> set[str]:
    """Códigos de logros cuya condición se cumple con este contexto."""
    cumplidos: set[str] = set()
    if ctx.sesiones_completadas >= 1:
        cumplidos.add("primera_sesion")
    if ctx.sesiones_completadas >= 5:
        cumplidos.add("sesiones_5")
    if ctx.sesiones_completadas >= 10:
        cumplidos.add("sesiones_10")
    if ctx.semana_perfecta:
        cumplidos.add("semana_perfecta")
    if ctx.racha >= 3:
        cumplidos.add("racha_3")
    if ctx.racha >= 8:
        cumplidos.add("racha_8")
    if ctx.hubo_pr:
        cumplidos.add("primer_pr")
    if ctx.xp_total >= 1000:
        cumplidos.add("xp_1000")
    if ctx.xp_total >= 5000:
        cumplidos.add("xp_5000")
    return cumplidos


def es_pr(peso_sesion: float | None, maximo_previo: float | None) -> bool:
    """PR = peso mayor que cualquier registro previo del mismo ejercicio (debe existir uno previo)."""
    return peso_sesion is not None and maximo_previo is not None and peso_sesion > maximo_previo


def sembrar_logros(session: Session) -> None:
    existentes = {l.codigo for l in session.exec(select(Logro)).all()}
    for d in CATALOGO:
        if d.codigo not in existentes:
            session.add(
                Logro(
                    codigo=d.codigo,
                    nombre=d.nombre,
                    descripcion=d.descripcion,
                    condicion=d.condicion,
                )
            )
    session.commit()
