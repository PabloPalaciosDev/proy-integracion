"""Tests unitarios de las reglas de gamificación (funciones puras)."""

import random
from datetime import date, timedelta

from app.services import logros, rachas, xp

# ---------- XP ----------


def test_xp_base_sin_series():
    d = xp.calcular_xp(0, completo_todas_las_series=False, peso_en_todas=False)
    assert d.total == 50


def test_xp_por_series():
    d = xp.calcular_xp(4, completo_todas_las_series=False, peso_en_todas=False)
    assert d.por_series == 20
    assert d.total == 70


def test_xp_todos_los_bonus():
    d = xp.calcular_xp(5, completo_todas_las_series=True, peso_en_todas=True)
    assert (d.base, d.por_series, d.bonus_todas_series, d.bonus_peso) == (50, 25, 20, 10)
    assert d.total == 105


def test_xp_bonus_peso_requiere_series():
    d = xp.calcular_xp(0, completo_todas_las_series=False, peso_en_todas=True)
    assert d.bonus_peso == 0


# ---------- Niveles ----------


def test_niveles_limites():
    assert xp.nivel_para_xp(0).nivel == 1
    primero_siguiente = xp.NIVELES[1][0]
    assert xp.nivel_para_xp(primero_siguiente - 1).nivel == 1
    n2 = xp.nivel_para_xp(primero_siguiente)
    assert n2.nivel == 2
    assert n2.xp_nivel == primero_siguiente
    assert n2.xp_siguiente == xp.NIVELES[2][0]


def test_nivel_maximo_sin_siguiente():
    info = xp.nivel_para_xp(10**9)
    assert info.nivel == len(xp.NIVELES)
    assert info.xp_siguiente is None


def test_tabla_niveles_ordenada():
    minimos = [m for m, _ in xp.NIVELES]
    assert minimos == sorted(minimos)
    assert minimos[0] == 0


def test_mensaje_motivacional_de_la_lista():
    assert xp.mensaje_motivacional(random.Random(1)) in xp.MENSAJES_MOTIVACIONALES


# ---------- Semanas y rachas ----------

INICIO = date(2026, 1, 5)


def test_numero_semana():
    assert rachas.numero_semana(INICIO, INICIO) == 1
    assert rachas.numero_semana(INICIO, INICIO + timedelta(days=6)) == 1
    assert rachas.numero_semana(INICIO, INICIO + timedelta(days=7)) == 2
    assert rachas.numero_semana(INICIO, INICIO - timedelta(days=1)) == 0


def test_rango_semana():
    assert rachas.rango_semana(INICIO, 2) == (INICIO + timedelta(days=7), INICIO + timedelta(days=13))


def test_semana_cumplida():
    assert rachas.semana_cumplida(3, 3)
    assert rachas.semana_cumplida(4, 3)
    assert not rachas.semana_cumplida(2, 3)
    assert not rachas.semana_cumplida(0, 0)  # semana sin días programados no cuenta


def test_racha_empieza_en_1():
    assert rachas.actualizar_racha(0, None, INICIO) == (1, INICIO)


def test_racha_continua_con_semana_consecutiva():
    s2 = INICIO + timedelta(weeks=1)
    assert rachas.actualizar_racha(1, INICIO, s2) == (2, s2)


def test_racha_no_se_duplica_en_la_misma_semana():
    assert rachas.actualizar_racha(2, INICIO, INICIO) == (2, INICIO)


def test_racha_se_reinicia_si_falta_una_semana():
    s3 = INICIO + timedelta(weeks=2)
    assert rachas.actualizar_racha(5, INICIO, s3) == (1, s3)


def test_racha_vigente_semana_en_curso_no_rompe():
    # Última cumplida = semana pasada; la actual aún no termina
    actual = INICIO + timedelta(weeks=1)
    assert rachas.racha_vigente(4, INICIO, actual) == 4
    assert rachas.racha_vigente(4, actual, actual) == 4


def test_racha_vigente_se_reinicia_a_cero():
    actual = INICIO + timedelta(weeks=2)
    assert rachas.racha_vigente(4, INICIO, actual) == 0
    assert rachas.racha_vigente(0, None, actual) == 0


# ---------- Logros ----------


def _ctx(**kw):
    base = dict(sesiones_completadas=0, semana_perfecta=False, racha=0, hubo_pr=False, xp_total=0)
    base.update(kw)
    return logros.ContextoLogros(**base)


def test_logros_vacio():
    assert logros.evaluar_logros(_ctx()) == set()


def test_logros_sesiones():
    assert logros.evaluar_logros(_ctx(sesiones_completadas=1)) == {"primera_sesion"}
    assert logros.evaluar_logros(_ctx(sesiones_completadas=5)) == {"primera_sesion", "sesiones_5"}
    assert {"sesiones_10"} <= logros.evaluar_logros(_ctx(sesiones_completadas=10))


def test_logros_racha_y_xp():
    r = logros.evaluar_logros(_ctx(racha=8, xp_total=5000))
    assert {"racha_3", "racha_8", "xp_1000", "xp_5000"} <= r
    r = logros.evaluar_logros(_ctx(racha=3, xp_total=999))
    assert "racha_3" in r and "racha_8" not in r and "xp_1000" not in r


def test_logros_semana_perfecta_y_pr():
    r = logros.evaluar_logros(_ctx(semana_perfecta=True, hubo_pr=True))
    assert r == {"semana_perfecta", "primer_pr"}


def test_es_pr():
    assert logros.es_pr(50, 45)
    assert not logros.es_pr(45, 45)
    assert not logros.es_pr(50, None)  # sin registro previo no hay PR
    assert not logros.es_pr(None, 40)


def test_catalogo_tiene_todos_los_codigos_evaluables():
    codigos = {d.codigo for d in logros.CATALOGO}
    todo = logros.evaluar_logros(
        _ctx(sesiones_completadas=10, semana_perfecta=True, racha=8, hubo_pr=True, xp_total=5000)
    )
    assert todo == codigos
