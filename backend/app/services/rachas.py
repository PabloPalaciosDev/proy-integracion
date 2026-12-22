"""Semanas del programa y rachas semanales.

Las semanas se cuentan desde la fecha de inicio de la asignación:
la semana 1 va de `fecha_inicio` a `fecha_inicio + 6 días`, etc.

Una semana se cumple si la atleta completa, dentro de ese rango de fechas,
al menos tantas sesiones como días programados tiene esa semana.
La racha sube si la semana cumplida es justo la siguiente a la última cumplida;
si hubo una semana sin cumplir en medio, la racha vuelve a empezar.
"""

from datetime import date, timedelta

# Sin programa asignado, una semana (lunes a domingo) se cumple con este número de sesiones
SESIONES_SEMANA_LIBRE = 3


def numero_semana(fecha_inicio: date, fecha: date) -> int:
    """Semana del programa (1, 2, ...) a la que pertenece `fecha`. 0 o negativo = antes de empezar."""
    dias = (fecha - fecha_inicio).days
    return dias // 7 + 1


def rango_semana(fecha_inicio: date, semana: int) -> tuple[date, date]:
    inicio = fecha_inicio + timedelta(weeks=semana - 1)
    return inicio, inicio + timedelta(days=6)


def semana_cumplida(sesiones_completadas: int, sesiones_programadas: int) -> bool:
    return sesiones_programadas > 0 and sesiones_completadas >= sesiones_programadas


def actualizar_racha(
    racha_actual: int,
    ultima_semana_cumplida: date | None,
    inicio_semana_cumplida: date,
) -> tuple[int, date]:
    """Devuelve (racha, ultima_semana_cumplida) tras cumplir la semana que empieza en `inicio_semana_cumplida`."""
    if ultima_semana_cumplida == inicio_semana_cumplida:
        return racha_actual, ultima_semana_cumplida
    if ultima_semana_cumplida is not None and inicio_semana_cumplida - ultima_semana_cumplida == timedelta(weeks=1):
        return racha_actual + 1, inicio_semana_cumplida
    return 1, inicio_semana_cumplida


def racha_vigente(
    racha_guardada: int,
    ultima_semana_cumplida: date | None,
    inicio_semana_actual: date,
) -> int:
    """Racha que se muestra hoy.

    La semana en curso no rompe la racha mientras no termine; pero si la semana
    anterior a la actual no se cumplió, la racha se reinicia a 0.
    """
    if ultima_semana_cumplida is None:
        return 0
    if ultima_semana_cumplida >= inicio_semana_actual - timedelta(weeks=1):
        return racha_guardada
    return 0


def semana_calendario(fecha: date) -> tuple[date, date]:
    """Lunes y domingo de la semana de `fecha` (se usa cuando no hay programa)."""
    lunes = fecha - timedelta(days=fecha.weekday())
    return lunes, lunes + timedelta(days=6)
