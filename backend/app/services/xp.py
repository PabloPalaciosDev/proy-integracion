"""XP por sesión, niveles y mensajes motivacionales."""

import random
from dataclasses import dataclass

XP_BASE = 50
XP_POR_SERIE = 5
XP_BONUS_TODAS_SERIES = 20
XP_BONUS_PESO_EN_TODAS = 10

# Tabla de niveles: (xp mínimo, nombre). Edítala libremente; debe ir en orden creciente.
NIVELES: list[tuple[int, str]] = [
    (0, "Recluta"),
    (200, "Constante"),
    (500, "Guerrera"),
    (1000, "Imparable"),
    (2000, "Titana"),
    (3500, "Leyenda"),
    (5000, "Diosa del Hierro"),
    (8000, "Inmortal"),
]

MENSAJES_MOTIVACIONALES: list[str] = [
    "¡Brutal! Hoy le ganaste a la versión de ayer. 💪",
    "Cada serie cuenta. ¡Hoy sumaste un montón!",
    "¡Eres imparable! La constancia es tu superpoder.",
    "Otro día, otra victoria. ¡Así se hace!",
    "Tu yo del futuro te está aplaudiendo. 👏",
    "¡Qué fuerza! Esto ya es un hábito de campeona.",
    "Sudaste, sumaste, ganaste. ¡Orgullo total!",
    "¡Misión cumplida! Ahora a descansar como reina.",
    "Lo difícil era empezar, y lo hiciste. ¡Enorme!",
    "¡Más fuerte que tus excusas! 🔥",
]


@dataclass(frozen=True)
class DesgloseXP:
    base: int
    por_series: int
    bonus_todas_series: int
    bonus_peso: int

    @property
    def total(self) -> int:
        return self.base + self.por_series + self.bonus_todas_series + self.bonus_peso


def calcular_xp(
    series_registradas: int,
    completo_todas_las_series: bool,
    peso_en_todas: bool,
) -> DesgloseXP:
    """XP de una sesión completada.

    - 50 base
    - +5 por serie registrada
    - +20 si completó todas las series prescritas
    - +10 si registró peso en todas las series registradas (requiere al menos una)
    """
    return DesgloseXP(
        base=XP_BASE,
        por_series=XP_POR_SERIE * max(series_registradas, 0),
        bonus_todas_series=XP_BONUS_TODAS_SERIES if completo_todas_las_series else 0,
        bonus_peso=(XP_BONUS_PESO_EN_TODAS if peso_en_todas and series_registradas > 0 else 0),
    )


# Sesión libre: sin prescripción, el bonus de "todas las series" se gana con una sesión completa
LIBRE_MIN_EJERCICIOS = 3
LIBRE_MIN_SERIES_POR_EJERCICIO = 3


def sesion_libre_completa(series_por_ejercicio: list[int]) -> bool:
    """Al menos 3 ejercicios con 3 o más series registradas cada uno."""
    return sum(1 for n in series_por_ejercicio if n >= LIBRE_MIN_SERIES_POR_EJERCICIO) >= LIBRE_MIN_EJERCICIOS


@dataclass(frozen=True)
class InfoNivel:
    nivel: int
    nombre: str
    xp_nivel: int
    xp_siguiente: int | None


def nivel_para_xp(xp_total: int) -> InfoNivel:
    indice = 0
    for i, (minimo, _) in enumerate(NIVELES):
        if xp_total >= minimo:
            indice = i
    siguiente = NIVELES[indice + 1][0] if indice + 1 < len(NIVELES) else None
    return InfoNivel(
        nivel=indice + 1,
        nombre=NIVELES[indice][1],
        xp_nivel=NIVELES[indice][0],
        xp_siguiente=siguiente,
    )


def mensaje_motivacional(rng: random.Random | None = None) -> str:
    return (rng or random).choice(MENSAJES_MOTIVACIONALES)
