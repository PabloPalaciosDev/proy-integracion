"""Entrenamiento libre (sin programa), catálogo, "última vez" y canción del día."""

from datetime import date, timedelta

from app.config import hoy
from app.services import catalogo, musica, rachas, xp


def _catalogo(c) -> dict[str, dict]:
    return {e["nombre"]: e for e in c.get("/api/catalogo").json()}


def _series(ejercicio_id: int, n: int, peso: float | None = 40, reps: int = 10, rpe: float | None = 8) -> list[dict]:
    return [
        {"ejercicio_id": ejercicio_id, "numero_serie": i, "peso_kg": peso, "reps": reps, "rpe": rpe}
        for i in range(1, n + 1)
    ]


def _sesion_libre(c, ejercicios: list[tuple[str, int, float]], grupos=("pierna",), fecha: date | None = None) -> dict:
    """Hace una sesión libre completa: [(nombre, series, peso)]. Devuelve la respuesta de finalizar."""
    cat = _catalogo(c)
    body: dict = {"grupos": list(grupos)}
    if fecha:
        body["fecha"] = fecha.isoformat()
    r = c.post("/api/sesiones/libre", json=body)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    series = [s for nombre, n, peso in ejercicios for s in _series(cat[nombre]["id"], n, peso)]
    r = c.put(f"/api/sesiones/{sid}/series", json=series)
    assert r.status_code == 200, r.text
    r = c.post(f"/api/sesiones/{sid}/finalizar", json={"sensacion": 5})
    assert r.status_code == 200, r.text
    return r.json()


# ---------- Unitarios ----------


def test_catalogo_tiene_todos_los_grupos_y_sin_duplicados():
    nombres = [n.lower() for lista in catalogo.CATALOGO.values() for n in lista]
    assert len(nombres) == len(set(nombres))
    assert set(catalogo.CATALOGO) == set(catalogo.NOMBRES_GRUPO)
    assert all(len(v) >= 6 for v in catalogo.CATALOGO.values())


def test_titulo_para_grupos():
    assert catalogo.titulo_para_grupos(["pierna"]) == "Pierna"
    assert catalogo.titulo_para_grupos(["pierna", "gluteo"]) == "Pierna y glúteo"
    assert catalogo.titulo_para_grupos(["espalda", "hombro", "brazos"]) == "Espalda, hombro y brazos"
    assert catalogo.titulo_para_grupos([]) == "Entrenamiento libre"


def test_sesion_libre_completa():
    assert xp.sesion_libre_completa([3, 3, 4])
    assert not xp.sesion_libre_completa([3, 3, 2])
    assert not xp.sesion_libre_completa([5, 5])


def test_semana_calendario_empieza_en_lunes():
    miercoles = date(2026, 12, 2)
    assert rachas.semana_calendario(miercoles) == (date(2026, 11, 30), date(2026, 12, 6))
    assert rachas.semana_calendario(date(2026, 11, 30))[0] == date(2026, 11, 30)


def test_musica_rota_artistas_y_es_estable():
    dias = [date(2026, 12, 1) + timedelta(days=i) for i in range(5)]
    artistas = {musica.recomendacion_del_dia(d).artista for d in dias}
    assert artistas == set(musica.ARTISTAS)  # 5 días seguidos = 5 artistas distintos
    assert musica.recomendacion_del_dia(dias[0]) == musica.recomendacion_del_dia(dias[0])
    r = musica.recomendacion_del_dia(dias[0])
    assert r.url.startswith("https://open.spotify.com/search/")


def test_musica_solo_artistas_pedidos():
    assert set(musica.CANCIONES) == {"Karol G", "Feid", "Rauw Alejandro", "Bad Bunny", "Taylor Swift"}
    for artista in musica.ARTISTAS:
        assert any(tipo == "playlist" for tipo, _ in musica.CANCIONES[artista])


# ---------- API ----------


def test_catalogo_y_ejercicio_propio(atleta_client):
    cat = _catalogo(atleta_client)
    assert cat["Hip thrust con barra"]["grupo"] == "gluteo"
    r = atleta_client.post("/api/catalogo", json={"nombre": "  Sentadilla   en Smith ", "grupo": "pierna"})
    assert r.status_code == 201
    assert r.json()["nombre"] == "Sentadilla en Smith" and r.json()["personalizado"]
    # Mismo nombre (sin importar mayúsculas) devuelve el existente
    r2 = atleta_client.post("/api/catalogo", json={"nombre": "sentadilla en smith", "grupo": "pierna"})
    assert r2.status_code == 200 and r2.json()["id"] == r.json()["id"]


def test_musica_hoy(atleta_client):
    r = atleta_client.get("/api/musica/hoy").json()
    assert r["artista"] in musica.ARTISTAS
    assert r["url"].startswith("https://open.spotify.com/search/")


def test_flujo_sesion_libre(atleta_client):
    r = atleta_client.post("/api/sesiones/libre", json={"grupos": ["pierna", "gluteo"]})
    assert r.status_code == 201
    sesion = r.json()
    assert sesion["libre"] and sesion["titulo"] == "Pierna y glúteo" and sesion["dia_id"] is None

    # Retomar devuelve la misma y /hoy la muestra aunque no haya programa
    assert atleta_client.post("/api/sesiones/libre", json={}).json()["id"] == sesion["id"]
    h = atleta_client.get("/api/hoy").json()
    assert h["estado"] == "sin_asignacion"
    assert h["sesion_libre_en_curso"]["id"] == sesion["id"]

    cat = _catalogo(atleta_client)
    series = (
        _series(cat["Sentadilla con barra"]["id"], 3)
        + _series(cat["Hip thrust con barra"]["id"], 3)
        + _series(cat["Prensa de piernas"]["id"], 3)
    )
    r = atleta_client.put(f"/api/sesiones/{sesion['id']}/series", json=series)
    assert r.status_code == 200
    guardada = r.json()
    assert guardada["series"][0]["ejercicio_nombre"] == "Sentadilla con barra"
    assert guardada["series"][0]["rpe"] == 8

    fin = atleta_client.post(f"/api/sesiones/{sesion['id']}/finalizar", json={}).json()
    # 9 series: 50 + 45 + 20 (3 ejercicios x 3 series) + 10 (peso en todas)
    assert fin["xp_ganado"] == 125
    assert {l["codigo"] for l in fin["logros_desbloqueados"]} == {"primera_sesion"}
    assert fin["sesion"]["dia_nombre"] == "Pierna y glúteo"


def test_sesion_libre_rechaza_ejercicio_de_programa(atleta_client):
    sid = atleta_client.post("/api/sesiones/libre", json={}).json()["id"]
    r = atleta_client.put(
        f"/api/sesiones/{sid}/series", json=[{"ejercicio_prescrito_id": 1, "numero_serie": 1, "reps": 5}]
    )
    assert r.status_code == 400
    r = atleta_client.put(f"/api/sesiones/{sid}/series", json=[{"numero_serie": 1, "reps": 5}])
    assert r.status_code == 422  # falta el ejercicio


def test_rpe_valida_medios_puntos(atleta_client):
    sid = atleta_client.post("/api/sesiones/libre", json={}).json()["id"]
    eid = _catalogo(atleta_client)["Plancha"]["id"]
    ok = atleta_client.put(f"/api/sesiones/{sid}/series", json=[{"ejercicio_id": eid, "numero_serie": 1, "rpe": 8.5}])
    assert ok.status_code == 200
    malo = atleta_client.put(f"/api/sesiones/{sid}/series", json=[{"ejercicio_id": eid, "numero_serie": 1, "rpe": 8.3}])
    assert malo.status_code == 422


def test_ultima_vez(atleta_client):
    _sesion_libre(atleta_client, [("Sentadilla con barra", 3, 40)], fecha=hoy() - timedelta(days=7))
    _sesion_libre(atleta_client, [("Sentadilla con barra", 2, 45), ("Curl femoral tumbada", 3, 20)])

    r = atleta_client.get(
        "/api/ejercicios/ultima-vez",
        params=[("nombres", "sentadilla con barra"), ("nombres", "Curl femoral tumbada"), ("nombres", "Nada")],
    ).json()
    assert [u["ejercicio"] for u in r] == ["sentadilla con barra", "Curl femoral tumbada"]
    sentadilla = r[0]
    # Solo la sesión más reciente, con sus series en orden
    assert sentadilla["fecha"] == hoy().isoformat()
    assert [(s["numero_serie"], s["peso_kg"], s["reps"], s["rpe"]) for s in sentadilla["series"]] == [
        (1, 45, 10, 8),
        (2, 45, 10, 8),
    ]
    # Excluyendo esa sesión aparece la anterior
    r = atleta_client.get(
        "/api/ejercicios/ultima-vez",
        params={"nombres": "Sentadilla con barra", "excluir_sesion": sentadilla["sesion_id"]},
    ).json()
    assert r[0]["series"][0]["peso_kg"] == 40 and len(r[0]["series"]) == 3


def test_ultima_vez_cruza_programa_y_libre(atleta_client, admin_client, programa_asignado):
    """Lo hecho en una sesión de programa aparece al hacer el mismo ejercicio en libre y viceversa."""
    prog = programa_asignado()
    dia = prog["dias"][0]
    sid = atleta_client.post("/api/sesiones", json={"dia_id": dia["id"]}).json()["id"]
    ej = dia["ejercicios"][0]  # "Sentadilla" del programa de ejemplo
    atleta_client.put(
        f"/api/sesiones/{sid}/series",
        json=[{"ejercicio_prescrito_id": ej["id"], "numero_serie": 1, "peso_kg": 50, "reps": 8, "rir_real": 2}],
    )
    atleta_client.post(f"/api/sesiones/{sid}/finalizar", json={})
    r = atleta_client.get("/api/ejercicios/ultima-vez", params={"nombres": "Sentadilla"}).json()
    assert r[0]["series"][0] == {"numero_serie": 1, "peso_kg": 50, "reps": 8, "rir_real": 2, "rpe": None}

    # La sesión libre cuenta para la semana del programa
    h = atleta_client.get("/api/hoy").json()
    antes = h["sesiones_completadas_semana"]
    _sesion_libre(atleta_client, [("Plancha", 1, None)], grupos=("core",))
    assert atleta_client.get("/api/hoy").json()["sesiones_completadas_semana"] == antes + 1


def test_pr_en_sesion_libre(atleta_client):
    _sesion_libre(atleta_client, [("Hip thrust con barra", 3, 60)])
    fin = _sesion_libre(atleta_client, [("Hip thrust con barra", 3, 70)])
    assert "primer_pr" in {l["codigo"] for l in fin["logros_desbloqueados"]}


def test_racha_sin_programa(atleta_client):
    lunes, _ = rachas.semana_calendario(hoy())
    for i in range(rachas.SESIONES_SEMANA_LIBRE):
        fin = _sesion_libre(atleta_client, [("Plancha", 1, None)], fecha=min(lunes + timedelta(days=i), hoy()))
    assert fin["progreso"]["racha_semanas"] == 1
    h = atleta_client.get("/api/hoy").json()
    assert h["sesiones_programadas"] == rachas.SESIONES_SEMANA_LIBRE
    assert h["sesiones_completadas_semana"] == rachas.SESIONES_SEMANA_LIBRE
    assert h["inicio_semana"] == lunes.isoformat()


def test_historial_y_ejercicios_incluyen_libres(atleta_client):
    _sesion_libre(atleta_client, [("Remo con mancuerna", 3, 14)], grupos=("espalda",))
    assert "Remo con mancuerna" in atleta_client.get("/api/ejercicios").json()
    h = atleta_client.get("/api/ejercicios/Remo con mancuerna/historial").json()
    assert h["puntos"][0]["peso_max"] == 14
    sesiones = atleta_client.get("/api/sesiones").json()
    assert sesiones[0]["libre"] and sesiones[0]["dia_nombre"] == "Espalda"


def test_meta_de_peso_con_sesion_libre(atleta_client):
    atleta_client.post(
        "/api/metas",
        json={
            "descripcion": "Hip thrust 80",
            "tipo": "peso_ejercicio",
            "ejercicio": "hip thrust con barra",
            "valor_objetivo": 80,
        },
    )
    _sesion_libre(atleta_client, [("Hip thrust con barra", 3, 80)])
    meta = atleta_client.get("/api/metas").json()[0]
    assert meta["cumplida"] and meta["valor_actual"] == 80


def test_descartar_sesion(atleta_client):
    sid = atleta_client.post("/api/sesiones/libre", json={}).json()["id"]
    eid = _catalogo(atleta_client)["Plancha"]["id"]
    atleta_client.put(f"/api/sesiones/{sid}/series", json=[{"ejercicio_id": eid, "numero_serie": 1, "reps": 30}])
    assert atleta_client.delete(f"/api/sesiones/{sid}").status_code == 204
    assert atleta_client.get("/api/hoy").json()["sesion_libre_en_curso"] is None
    # Una sesión terminada no se puede descartar
    fin = _sesion_libre(atleta_client, [("Plancha", 1, None)])
    assert atleta_client.delete(f"/api/sesiones/{fin['sesion']['id']}").status_code == 409


def test_no_puede_tocar_sesion_ajena(atleta_client, admin_client):
    sid = atleta_client.post("/api/sesiones/libre", json={}).json()["id"]
    assert admin_client.delete(f"/api/sesiones/{sid}").status_code == 404
    assert admin_client.post(f"/api/sesiones/{sid}/finalizar", json={}).status_code == 404
