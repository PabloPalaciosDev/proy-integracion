"""Lógica pura de métricas de salud (sin base de datos). Informativa: no es consejo médico."""

from collections.abc import Sequence
from statistics import mean


def imc(peso_kg: float | None, altura_cm: float | None) -> float | None:
    if not peso_kg or not altura_cm or altura_cm <= 0:
        return None
    m = altura_cm / 100
    return round(peso_kg / (m * m), 1)


def categoria_imc(valor: float | None) -> str | None:
    if valor is None:
        return None
    if valor < 18.5:
        return "Bajo peso"
    if valor < 25:
        return "Peso normal"
    if valor < 30:
        return "Sobrepeso"
    return "Obesidad"


def promedio(valores: Sequence[float | None]) -> float | None:
    v = [x for x in valores if x is not None]
    return round(mean(v), 1) if v else None


def tendencia(valores_cronologicos: Sequence[float | None], umbral: float = 0.2) -> str | None:
    """'sube' | 'baja' | 'estable' comparando la primera y la segunda mitad. None si hay < 2 datos."""
    v = [x for x in valores_cronologicos if x is not None]
    if len(v) < 2:
        return None
    mitad = len(v) // 2
    delta = mean(v[mitad:]) - mean(v[:mitad])
    if abs(delta) < umbral:
        return "estable"
    return "sube" if delta > 0 else "baja"


def aviso_descanso(horas_sueno: float | None, dolor: int | None) -> str | None:
    """Mensaje amable si el último registro sugiere descansar. Nunca diagnostica."""
    if dolor is not None and dolor >= 7:
        return "Reportaste dolor alto. Hoy conviene descansar o entrenar suave; si persiste, consulta a un profesional."
    if horas_sueno is not None and horas_sueno < 5:
        return "Dormiste poco. Considera bajar la intensidad hoy."
    return None
