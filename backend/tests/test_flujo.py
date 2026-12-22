"""Flujo completo: hoy -> sesión -> series -> finalizar (XP, logros, racha, metas)."""

from datetime import timedelta

from app.config import hoy


def _series_completas(dia: dict, peso: float = 40.0) -> list[dict]:
    return [
        {"ejercicio_prescrito_id": e["id"], "numero_serie": n, "peso_kg": peso, "reps": 10, "rir_real": 2}
        for e in dia["ejercicios"]
        for n in range(1, e["series"] + 1)
    ]


def _entrenar(c, dia_id: int | None = None, fecha=None, peso: float = 40.0, series=None) -> dict:
    h = c.get("/api/hoy", params={"dia_id": dia_id} if dia_id else None).json()
    assert h["estado"] == "entrenar", h
    dia = h["dia"]
    body = {"dia_id": dia["id"]}
    if fecha:
        body["fecha"] = fecha.isoformat()
    r = c.post("/api/sesiones", json=body)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = c.put(f"/api/sesiones/{sid}/series", json=series if series is not None else _series_completas(dia, peso))
    assert r.status_code == 200, r.text
    r = c.post(f"/api/sesiones/{sid}/finalizar", json={"duracion_min": 45, "sensacion": 4})
    assert r.status_code == 200, r.text
    return r.json()


def test_hoy_sin_asignacion(atleta_client):
    assert atleta_client.get("/api/hoy").json()["estado"] == "sin_asignacion"


def test_hoy_devuelve_primer_dia(atleta_client, programa_asignado):
    programa_asignado()
    h = atleta_client.get("/api/hoy").json()
    assert h["estado"] == "entrenar"
    assert h["semana"] == 1
    assert h["dia"]["numero_dia"] == 1
    assert h["dia"]["url_playlist"].startswith("https://")
    assert len(h["dias_semana"]) == 2


def test_primera_sesion_completa(atleta_client, programa_asignado):
    programa_asignado()
    res = _entrenar(atleta_client)
    # 5 series registradas: 50 + 25 + 20 (todas) + 10 (peso en todas)
    assert res["xp_ganado"] == 105
    assert res["desglose"]["total"] == 105
    codigos = {l["codigo"] for l in res["logros_desbloqueados"]}
    assert codigos == {"primera_sesion"}
    assert res["mensaje"]
    assert res["progreso"]["xp_total"] == 105
    assert res["sesion"]["completada"] is True

    # Hoy pasa al día 2
    h = atleta_client.get("/api/hoy").json()
    assert h["dia"]["numero_dia"] == 2
    assert h["dias_semana"][0]["completado"] is True


def test_sesion_parcial_sin_bonus(atleta_client, programa_asignado):
    programa_asignado()
    h = atleta_client.get("/api/hoy").json()
    ej = h["dia"]["ejercicios"][0]
    series = [{"ejercicio_prescrito_id": ej["id"], "numero_serie": 1, "reps": 8}]  # sin peso
    res = _entrenar(atleta_client, series=series)
    assert res["xp_ganado"] == 55


def test_no_se_puede_finalizar_dos_veces(atleta_client, programa_asignado):
    programa_asignado()
    res = _entrenar(atleta_client)
    sid = res["sesion"]["id"]
    assert atleta_client.post(f"/api/sesiones/{sid}/finalizar", json={}).status_code == 409
    assert atleta_client.put(f"/api/sesiones/{sid}/series", json=[]).status_code == 409


def test_series_fuera_de_prescripcion(atleta_client, programa_asignado):
    programa_asignado()
    dia = atleta_client.get("/api/hoy").json()["dia"]
    sid = atleta_client.post("/api/sesiones", json={"dia_id": dia["id"]}).json()["id"]
    ej = dia["ejercicios"][0]
    r = atleta_client.put(
        f"/api/sesiones/{sid}/series",
        json=[{"ejercicio_prescrito_id": ej["id"], "numero_serie": ej["series"] + 1, "reps": 5}],
    )
    assert r.status_code == 400


def test_retomar_sesion_en_curso(atleta_client, programa_asignado):
    programa_asignado()
    dia = atleta_client.get("/api/hoy").json()["dia"]
    r1 = atleta_client.post("/api/sesiones", json={"dia_id": dia["id"]})
    r2 = atleta_client.post("/api/sesiones", json={"dia_id": dia["id"]})
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
    assert atleta_client.get("/api/hoy").json()["sesion_en_curso"]["id"] == r1.json()["id"]


def test_semana_perfecta_y_racha(atleta_client, programa_asignado):
    programa_asignado()
    _entrenar(atleta_client)
    res = _entrenar(atleta_client)
    codigos = {l["codigo"] for l in res["logros_desbloqueados"]}
    assert "semana_perfecta" in codigos
    assert res["progreso"]["racha_semanas"] == 1
    assert atleta_client.get("/api/hoy").json()["estado"] == "semana_completada"


def _completar_semana(c, programa: dict, semana: int, fecha, con_series: bool = True):
    res = None
    for dia in (d for d in programa["dias"] if d["semana"] == semana):
        r = c.post("/api/sesiones", json={"dia_id": dia["id"], "fecha": fecha.isoformat()})
        assert r.status_code == 201, r.text
        sid = r.json()["id"]
        if con_series:
            c.put(f"/api/sesiones/{sid}/series", json=_series_completas(dia))
        res = c.post(f"/api/sesiones/{sid}/finalizar", json={}).json()
    return res


def test_racha_de_3_semanas(atleta_client, programa_asignado):
    inicio = hoy() - timedelta(days=14)  # hoy es la semana 3
    programa = programa_asignado(dias_atras=14)
    res = None
    for semana in range(1, 4):
        res = _completar_semana(atleta_client, programa, semana, inicio + timedelta(weeks=semana - 1))
    assert res["progreso"]["racha_semanas"] == 3
    logros = {l["codigo"]: l["desbloqueado"] for l in atleta_client.get("/api/logros").json()}
    assert logros["racha_3"] and logros["sesiones_5"] and not logros["racha_8"]


def test_racha_se_reinicia_si_falla_semana(atleta_client, programa_asignado):
    inicio = hoy() - timedelta(days=14)
    programa = programa_asignado(dias_atras=14)
    # Cumple solo la semana 1; la semana 2 queda vacía; hoy es semana 3
    _completar_semana(atleta_client, programa, 1, inicio, con_series=False)
    assert atleta_client.get("/api/progreso").json()["racha_semanas"] == 0
    # Al cumplir la semana 3 la racha vuelve a empezar en 1
    res = _completar_semana(atleta_client, programa, 3, hoy(), con_series=False)
    assert res["progreso"]["racha_semanas"] == 1


def test_primer_pr(atleta_client, programa_asignado):
    programa_asignado()
    r1 = _entrenar(atleta_client, peso=40)
    assert "primer_pr" not in {l["codigo"] for l in r1["logros_desbloqueados"]}
    r2 = _entrenar(atleta_client, peso=45)  # día 2 tiene los mismos ejercicios
    assert "primer_pr" in {l["codigo"] for l in r2["logros_desbloqueados"]}


def test_metas(atleta_client, admin_client, programa_asignado, usuarios):
    programa_asignado()
    r = atleta_client.post(
        "/api/metas", json={"descripcion": "2 sesiones", "tipo": "sesiones_totales", "valor_objetivo": 2}
    )
    assert r.status_code == 201
    r = admin_client.post(
        "/api/metas",
        json={
            "descripcion": "Sentadilla 50 kg",
            "tipo": "peso_ejercicio",
            "ejercicio": "sentadilla",
            "valor_objetivo": 50,
            "usuario_id": usuarios["atleta"].id,
        },
    )
    assert r.status_code == 201
    _entrenar(atleta_client, peso=42.5)
    _entrenar(atleta_client, peso=50)
    metas = {m["descripcion"]: m for m in atleta_client.get("/api/metas").json()}
    assert metas["2 sesiones"]["valor_actual"] == 2 and metas["2 sesiones"]["cumplida"]
    assert metas["Sentadilla 50 kg"]["valor_actual"] == 50 and metas["Sentadilla 50 kg"]["cumplida"]

    mid = metas["2 sesiones"]["id"]
    r = atleta_client.patch(f"/api/metas/{mid}", json={"descripcion": "Dos sesiones"})
    assert r.status_code == 200 and r.json()["descripcion"] == "Dos sesiones"


def test_meta_peso_sin_ejercicio_invalida(atleta_client):
    r = atleta_client.post("/api/metas", json={"descripcion": "x", "tipo": "peso_ejercicio", "valor_objetivo": 10})
    assert r.status_code == 422


def test_historial_y_sesiones(atleta_client, programa_asignado):
    programa_asignado()
    _entrenar(atleta_client, peso=40)
    _entrenar(atleta_client, peso=45)
    sesiones = atleta_client.get("/api/sesiones").json()
    assert len(sesiones) == 2
    assert atleta_client.get("/api/ejercicios").json() == ["Hip thrust", "Sentadilla"]
    h = atleta_client.get("/api/ejercicios/Sentadilla/historial").json()
    assert [p["peso_max"] for p in h["puntos"]] == [40, 45]
    d = hoy().isoformat()
    assert len(atleta_client.get(f"/api/sesiones?desde={d}&hasta={d}").json()) == 2


def test_no_borra_programa_con_sesiones(admin_client, atleta_client, programa_asignado):
    prog = programa_asignado()
    _entrenar(atleta_client)
    assert admin_client.delete(f"/api/programas/{prog['id']}").status_code == 409
