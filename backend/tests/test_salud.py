"""Salud: cifrado en reposo, permisos por objeto, validación, CSRF/cabeceras y auditoría."""

import json
import logging
from datetime import timedelta

from sqlmodel import Session, select

from app import cifrado
from app.config import hoy
from app.models import PerfilSalud, RegistroSalud
from app.services import salud as calc

from .conftest import PASSWORD, login


def _registro(**extra) -> dict:
    return {"fecha": hoy().isoformat(), "peso_kg": 60.5, "horas_sueno": 7.5, "agua_ml": 2000, **extra}


# ---------- servicios puros ----------


def test_imc_y_categoria():
    assert calc.imc(60, 165) == 22.0
    assert calc.categoria_imc(22.0) == "Peso normal"
    assert calc.categoria_imc(17) == "Bajo peso"
    assert calc.categoria_imc(27) == "Sobrepeso"
    assert calc.categoria_imc(31) == "Obesidad"
    assert calc.imc(None, 165) is None and calc.imc(60, 0) is None


def test_tendencia_y_promedio():
    assert calc.tendencia([60, 60.1]) == "estable"
    assert calc.tendencia([62, 61, 60, 59]) == "baja"
    assert calc.tendencia([59, 60, 61, 62]) == "sube"
    assert calc.tendencia([60]) is None
    assert calc.promedio([None, 6, 8]) == 7.0 and calc.promedio([None]) is None


def test_aviso_descanso():
    assert "dolor" in calc.aviso_descanso(8, 8).lower()
    assert "poco" in calc.aviso_descanso(4, 1)
    assert calc.aviso_descanso(8, 2) is None


def test_cifrado_ida_y_vuelta():
    c = cifrado.cifrar("rodilla derecha")
    assert c.startswith("enc1:") and "rodilla" not in c
    assert cifrado.descifrar(c) == "rodilla derecha"
    assert cifrado.descifrar("texto antiguo") == "texto antiguo"
    assert cifrado.descifrar("enc1:manipulado") is None
    assert cifrado.cifrar("") is None


# ---------- API ----------


def test_perfil_se_guarda_cifrado_en_bd(atleta_client, engine, usuarios):
    r = atleta_client.put(
        "/api/salud/perfil",
        json={"altura_cm": 165, "objetivo": "Fuerza", "lesiones": "rodilla izquierda", "alergias": "penicilina"},
    )
    assert r.status_code == 200
    assert r.json()["lesiones"] == "rodilla izquierda"
    with Session(engine) as s:
        fila = s.get(PerfilSalud, usuarios["atleta"].id)
        assert "rodilla" not in fila.lesiones and "penicilina" not in fila.alergias
        assert fila.lesiones.startswith("enc1:")
    assert atleta_client.get("/api/salud/perfil").json()["alergias"] == "penicilina"


def test_registro_upsert_y_notas_cifradas(atleta_client, engine, usuarios):
    assert atleta_client.post("/api/salud/registros", json=_registro(notas="me dolió la espalda")).status_code == 201
    r = atleta_client.post("/api/salud/registros", json=_registro(peso_kg=61.0))
    assert r.status_code == 201
    lista = atleta_client.get("/api/salud/registros").json()
    assert len(lista) == 1 and lista[0]["peso_kg"] == 61.0 and lista[0]["notas"] is None
    atleta_client.post("/api/salud/registros", json=_registro(notas="secreto médico"))
    with Session(engine) as s:
        fila = s.exec(select(RegistroSalud)).one()
        assert "secreto" not in fila.notas


def test_validacion_de_rangos(atleta_client):
    for malo in ({"peso_kg": 5}, {"dolor": 11}, {"energia": 0}, {"fc_reposo": 500}, {"horas_sueno": 30}):
        assert atleta_client.post("/api/salud/registros", json=_registro(**malo)).status_code == 422
    futura = (hoy() + timedelta(days=1)).isoformat()
    assert atleta_client.post("/api/salud/registros", json=_registro(fecha=futura)).status_code == 422
    assert atleta_client.put("/api/salud/perfil", json={"altura_cm": 20}).status_code == 422
    assert atleta_client.put("/api/salud/perfil", json={"lesiones": "x" * 1001}).status_code == 422


def test_sin_sesion_401(client):
    assert client.get("/api/salud/registros").status_code == 401
    assert client.get("/api/salud/perfil").status_code == 401
    assert client.post("/api/salud/registros", json=_registro()).status_code == 401


def test_atleta_no_lee_salud_de_otro(atleta_client, usuarios):
    for ruta in ("perfil", "registros", "resumen"):
        assert atleta_client.get(f"/api/salud/{ruta}?usuario_id={usuarios['admin'].id}").status_code == 403


def test_idor_no_puede_borrar_registro_ajeno(admin_client, atleta_client, engine, usuarios):
    rid = atleta_client.post("/api/salud/registros", json=_registro()).json()["id"]
    assert admin_client.delete(f"/api/salud/registros/{rid}").status_code == 404  # ni el admin
    assert admin_client.delete("/api/salud/registros/99999").status_code == 404  # mismo mensaje si no existe
    assert atleta_client.delete(f"/api/salud/registros/{rid}").status_code == 204


def test_admin_lee_y_queda_auditado(admin_client, atleta_client, usuarios, caplog):
    atleta_client.put("/api/salud/perfil", json={"lesiones": "hombro"})
    caplog.set_level(logging.INFO, logger="gym.seguridad")
    logger = logging.getLogger("gym.seguridad")
    logger.propagate = True
    try:
        r = admin_client.get(f"/api/salud/perfil?usuario_id={usuarios['atleta'].id}")
    finally:
        logger.propagate = False
    assert r.status_code == 200 and r.json()["lesiones"] == "hombro"
    eventos = [json.loads(x.message) for x in caplog.records if x.name == "gym.seguridad"]
    assert any(e["evento"] == "salud.lectura_admin" and e["objetivo_id"] == usuarios["atleta"].id for e in eventos)
    assert "hombro" not in caplog.text


def test_resumen(atleta_client):
    atleta_client.put("/api/salud/perfil", json={"altura_cm": 165})
    atleta_client.post("/api/salud/registros", json=_registro(peso_kg=60, dolor=8, horas_sueno=7))
    r = atleta_client.get("/api/salud/resumen").json()
    assert r["imc"] == 22.0 and r["categoria_imc"] == "Peso normal"
    assert r["registros_7d"] == 1 and r["sueno_promedio_7d"] == 7.0
    assert "dolor" in r["aviso"].lower()


# ---------- CSRF, cabeceras, errores, logs de login ----------


def test_csrf_bloquea_origen_ajeno(atleta_client):
    r = atleta_client.post("/api/salud/registros", json=_registro(), headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = atleta_client.post("/api/salud/registros", json=_registro(), headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    r = atleta_client.post("/api/salud/registros", json=_registro(), headers={"Origin": "https://testserver"})
    assert r.status_code == 201


def test_health_en_la_raiz(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"estado": "ok"}
    assert r.headers["x-content-type-options"] == "nosniff"


def test_cabeceras_de_seguridad(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["strict-transport-security"].startswith("max-age=")


def test_login_registra_eventos_sin_secretos(client, caplog):
    logger = logging.getLogger("gym.seguridad")
    logger.propagate = True
    caplog.set_level(logging.INFO, logger="gym.seguridad")
    try:
        client.post("/api/auth/login", json={"nombre": "ana", "password": "mala-clave-123"})
        login(client, "ana")
    finally:
        logger.propagate = False
    tipos = [json.loads(x.message)["evento"] for x in caplog.records if x.name == "gym.seguridad"]
    assert "login.fallido" in tipos and "login.ok" in tipos
    assert "mala-clave-123" not in caplog.text and PASSWORD not in caplog.text


def test_fuerza_bruta_queda_registrada_y_se_detiene(client, caplog):
    logger = logging.getLogger("gym.seguridad")
    logger.propagate = True
    caplog.set_level(logging.INFO, logger="gym.seguridad")
    try:
        codigos = [
            client.post("/api/auth/login", json={"nombre": "ana", "password": f"x{i}"}).status_code for i in range(8)
        ]
    finally:
        logger.propagate = False
    assert codigos[:5] == [401] * 5 and set(codigos[5:]) == {429}
    assert "login.bloqueado_rate_limit" in caplog.text
