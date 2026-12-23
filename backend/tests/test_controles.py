"""Controles añadidos tras el análisis del Check 2 (H01, H02, H05, H07) y el arranque en Render."""

import io
import zipfile

import pytest
from sqlmodel import Session, select

from app import arranque, cli
from app.auth import verificar_password
from app.config import Settings
from app.models import Rol, Usuario
from app.services.importador import ErrorImportacion, leer_xlsx

from .conftest import login

CLAVE = "x" * 40


# ---------- H02: cierre de sesión real ----------


def test_logout_revoca_el_token_en_el_servidor(atleta_client):
    token = atleta_client.cookies.get("gym_session")
    assert token
    assert atleta_client.post("/api/auth/logout").status_code == 204
    # Un atacante que copió el token antes del logout ya no puede usarlo
    atleta_client.cookies.set("gym_session", token, domain="testserver.local")
    assert atleta_client.get("/api/auth/me").status_code == 401


def test_logout_cierra_las_demas_sesiones(engine, usuarios):
    from .conftest import _cliente

    movil = login(_cliente(engine), "ana")
    pc = login(_cliente(engine), "ana")
    assert pc.post("/api/auth/logout").status_code == 204
    assert movil.get("/api/auth/me").status_code == 401
    # Volver a entrar funciona
    assert login(movil, "ana").get("/api/auth/me").status_code == 200


def test_logout_sin_sesion_no_falla(client):
    assert client.post("/api/auth/logout").status_code == 204


def test_token_sin_exp_rechazado(client, usuarios):
    import jwt

    token = jwt.encode({"sub": str(usuarios["atleta"].id), "ver": 0}, "clave-de-test-suficientemente-larga-para-hs256")
    client.cookies.set("gym_session", token)
    assert client.get("/api/auth/me").status_code == 401


# ---------- H01: configuración insegura ----------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"entorno": "produccion", "cookie_secure": False, "secret_key": CLAVE},
        {"entorno": "produccion", "cookie_secure": True, "secret_key": "corta"},
        {"entorno": "produccion", "cookie_secure": True, "secret_key": "cambia-esto-en-produccion"},
        {"entorno": "pruebas", "cookie_secure": True, "secret_key": CLAVE},
        {"entorno": "desarrollo", "cookie_secure": False, "secret_key": ""},
    ],
)
def test_configuracion_insegura_no_arranca(kwargs):
    with pytest.raises(RuntimeError):
        Settings(**kwargs).validar_produccion()


def test_configuraciones_validas():
    Settings(entorno="produccion", cookie_secure=True, secret_key=CLAVE).validar_produccion()
    Settings(entorno="desarrollo", cookie_secure=False, secret_key="dev").validar_produccion()


def test_produccion_por_defecto():
    assert Settings(_env_file=None).entorno == "produccion"


# ---------- Usuarios iniciales (Render sin Shell) ----------


def _settings(**kw) -> Settings:
    base = {"entorno": "produccion", "cookie_secure": True, "secret_key": CLAVE}
    return Settings(_env_file=None, **(base | kw))


def test_crea_usuarios_iniciales_una_sola_vez(engine):
    s = _settings(
        admin_usuario="coach",
        admin_password="clave-admin-larga",
        atleta_usuario="ana2",
        atleta_password="clave-atleta-1",
    )
    assert arranque.crear_usuarios_iniciales(s, engine) == ["coach", "ana2"]
    assert arranque.crear_usuarios_iniciales(s, engine) == []  # idempotente
    with Session(engine) as ses:
        coach = ses.exec(select(Usuario).where(Usuario.nombre == "coach")).one()
        assert coach.rol == Rol.admin
        assert coach.password_hash.startswith("$argon2id$")
        assert verificar_password("clave-admin-larga", coach.password_hash)


def test_no_sobrescribe_un_usuario_existente(engine, usuarios):
    s = _settings(admin_usuario="admin", admin_password="otra-clave-distinta")
    assert arranque.crear_usuarios_iniciales(s, engine) == []
    with Session(engine) as ses:
        admin = ses.exec(select(Usuario).where(Usuario.nombre == "admin")).one()
        assert not verificar_password("otra-clave-distinta", admin.password_hash)


def test_sin_variables_no_crea_nada(engine):
    assert arranque.crear_usuarios_iniciales(_settings(), engine) == []


# Contraseñas de prueba ficticias, construidas para no parecer un secreto real (Gitleaks, regla generic-api-key)
@pytest.mark.parametrize("kw", [{"admin_usuario": "coach", "admin_password": "x" * 4}, {"admin_password": "x" * 14}])
def test_usuario_inicial_mal_configurado_detiene_el_arranque(engine, kw):
    with pytest.raises(RuntimeError):
        arranque.crear_usuarios_iniciales(_settings(**kw), engine)


# ---------- H07: la CLI no acepta contraseñas como argumento ----------


def test_cli_rechaza_password_como_argumento():
    with pytest.raises(SystemExit):
        cli.main(["crear-usuario", "--nombre", "x", "--password", "secreta123"])


# ---------- H05: importación de Excel ----------


def _zip(entradas: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in entradas.items():
            z.writestr(nombre, datos)
    return buf.getvalue()


def test_bomba_de_descompresion_se_rechaza_antes_de_abrir():
    bomba = _zip({"xl/worksheets/sheet1.xml": b"0" * (25 * 1024 * 1024)})
    assert len(bomba) < 2 * 1024 * 1024  # pasa el límite de tamaño comprimido
    with pytest.raises(ErrorImportacion, match="descomprimido"):
        leer_xlsx(bomba)


def test_demasiadas_entradas_zip():
    with pytest.raises(ErrorImportacion):
        leer_xlsx(_zip({f"f{i}.xml": b"x" for i in range(300)}))


def test_no_es_un_zip():
    with pytest.raises(ErrorImportacion):
        leer_xlsx(b"no soy un excel")


# ---------- Errores sin detalles internos ----------


def test_error_inesperado_responde_500_generico(engine, usuarios):
    from fastapi.testclient import TestClient

    from app.db import get_session
    from app.main import app

    def _rota():
        raise ValueError("detalle interno /ruta/secreta.py línea 42")
        yield  # pragma: no cover

    app.dependency_overrides[get_session] = _rota
    c = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    r = c.post("/api/auth/login", json={"nombre": "ana", "password": "x"})
    assert r.status_code == 500
    assert r.json() == {"detail": "Error interno del servidor"}
    assert "secreta" not in r.text


# ---------- Fuerza bruta distribuida (H09): límite por cuenta además de por IP ----------


def test_limite_por_cuenta_aunque_cambie_la_ip(client):
    from app.auth import login_limiter
    from app.config import get_settings

    maximo = get_settings().login_max_intentos
    for i in range(maximo):
        login_limiter.limpiar("ip:testclient")  # simula que cada intento llega desde una IP distinta
        r = client.post("/api/auth/login", json={"nombre": "Ana ", "password": f"x{i}"})
        assert r.status_code == 401
    login_limiter.limpiar("ip:testclient")
    # Sexto intento contra la misma cuenta (otra capitalización/espacios): bloqueado
    assert client.post("/api/auth/login", json={"nombre": "ana", "password": "y"}).status_code == 429


def test_limitador_purga_claves_viejas():
    import time

    from app.auth import RateLimiter

    rl = RateLimiter()
    for i in range(5):
        assert rl.permitir(f"k{i}", 5, 60)
    rl._purgar(time.monotonic() + 120, 60)  # dos minutos después: todas caducaron
    assert rl._intentos == {}


# ---------- T1: acceso por objeto a sesiones de entrenamiento ----------


def test_no_se_puede_tocar_la_sesion_de_otro_usuario(atleta_client, admin_client, programa_asignado):
    programa_asignado()
    dia = atleta_client.get("/api/hoy").json()["dia"]
    sid = atleta_client.post("/api/sesiones", json={"dia_id": dia["id"]}).json()["id"]
    # Otro usuario (aunque sea admin) recibe el mismo 404 que con un id inexistente
    assert admin_client.put(f"/api/sesiones/{sid}/series", json=[]).status_code == 404
    assert admin_client.post(f"/api/sesiones/{sid}/finalizar", json={}).status_code == 404
    assert admin_client.delete(f"/api/sesiones/{sid}").status_code == 404
    assert admin_client.delete("/api/sesiones/999999").status_code == 404
    # La sesión sigue intacta para su dueña
    assert atleta_client.delete(f"/api/sesiones/{sid}").status_code == 204
