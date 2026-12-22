from .conftest import PROGRAMA_EJEMPLO


def test_atleta_no_puede_crear_programa(atleta_client):
    r = atleta_client.post("/api/programas", json=PROGRAMA_EJEMPLO)
    assert r.status_code == 403


def test_atleta_no_puede_editar_ni_borrar_programa(admin_client, atleta_client):
    pid = admin_client.post("/api/programas", json=PROGRAMA_EJEMPLO).json()["id"]
    assert atleta_client.put(f"/api/programas/{pid}", json=PROGRAMA_EJEMPLO).status_code == 403
    assert atleta_client.delete(f"/api/programas/{pid}").status_code == 403
    assert atleta_client.get("/api/programas").status_code == 403


def test_atleta_no_puede_asignar(atleta_client, usuarios):
    r = atleta_client.post(
        "/api/asignaciones",
        json={"programa_id": 1, "usuario_id": usuarios["atleta"].id, "fecha_inicio": "2026-01-01"},
    )
    assert r.status_code == 403


def test_sin_sesion_401(client):
    assert client.post("/api/programas", json=PROGRAMA_EJEMPLO).status_code == 401
    assert client.get("/api/hoy").status_code == 401


def test_atleta_no_ve_datos_de_otro(atleta_client, usuarios):
    r = atleta_client.get(f"/api/progreso?usuario_id={usuarios['admin'].id}")
    assert r.status_code == 403


def test_admin_ve_progreso_de_atleta(admin_client, usuarios):
    r = admin_client.get(f"/api/progreso?usuario_id={usuarios['atleta'].id}")
    assert r.status_code == 200
    assert r.json()["xp_total"] == 0


def test_admin_crud_programa(admin_client):
    r = admin_client.post("/api/programas", json=PROGRAMA_EJEMPLO)
    assert r.status_code == 201
    prog = r.json()
    assert len(prog["dias"]) == 8
    assert prog["dias"][0]["ejercicios"][0]["nombre"] == "Sentadilla"

    # Editar: renombrar, quitar el último día y cambiar un ejercicio
    dias = prog["dias"][:-1]
    dias[0]["ejercicios"][0]["series"] = 4
    dias[0]["nombre"] = "Pierna fuerte"
    r = admin_client.put(f"/api/programas/{prog['id']}", json={"nombre": "Nuevo", "semanas_total": 4, "dias": dias})
    assert r.status_code == 200, r.text
    editado = r.json()
    assert editado["nombre"] == "Nuevo"
    assert len(editado["dias"]) == 7
    assert editado["dias"][0]["id"] == prog["dias"][0]["id"]
    assert editado["dias"][0]["nombre"] == "Pierna fuerte"
    assert editado["dias"][0]["ejercicios"][0]["series"] == 4

    assert admin_client.delete(f"/api/programas/{prog['id']}").status_code == 204
    assert admin_client.get(f"/api/programas/{prog['id']}").status_code == 404


def test_programa_valida_semanas(admin_client):
    malo = {**PROGRAMA_EJEMPLO, "semanas_total": 2}
    assert admin_client.post("/api/programas", json=malo).status_code == 422
