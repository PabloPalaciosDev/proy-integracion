from app.config import get_settings

from .conftest import PASSWORD


def test_login_correcto_pone_cookie_segura(client):
    r = client.post("/api/auth/login", json={"nombre": "ana", "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["rol"] == "atleta"
    cookie = r.headers["set-cookie"].lower()
    assert get_settings().cookie_nombre in cookie
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie


def test_login_incorrecto(client):
    r = client.post("/api/auth/login", json={"nombre": "ana", "password": "mala"})
    assert r.status_code == 401
    r = client.post("/api/auth/login", json={"nombre": "nadie", "password": PASSWORD})
    assert r.status_code == 401


def test_me_requiere_sesion(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_y_logout(atleta_client):
    r = atleta_client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["nombre"] == "ana"
    assert atleta_client.post("/api/auth/logout").status_code == 204
    assert atleta_client.get("/api/auth/me").status_code == 401


def test_token_invalido(client):
    client.cookies.set(get_settings().cookie_nombre, "basura")
    assert client.get("/api/auth/me").status_code == 401


def test_password_no_en_texto_plano(session, usuarios):
    assert usuarios["atleta"].password_hash != PASSWORD
    assert usuarios["atleta"].password_hash.startswith("$argon2")


def test_rate_limit_login(client):
    maximo = get_settings().login_max_intentos
    for _ in range(maximo):
        assert client.post("/api/auth/login", json={"nombre": "ana", "password": "x"}).status_code == 401
    r = client.post("/api/auth/login", json={"nombre": "ana", "password": PASSWORD})
    assert r.status_code == 429


def test_no_hay_registro_publico(client):
    rutas = {getattr(r, "path", "") for r in client.app.routes}
    assert not any("registro" in p or "register" in p or "signup" in p for p in rutas)


def test_produccion_exige_secret_key():
    import pytest

    from app.config import Settings

    # entorno explícito: la prueba no debe depender del backend/.env de quien la ejecuta
    prod = "produccion"
    with pytest.raises(RuntimeError):
        Settings(entorno=prod, cookie_secure=True, secret_key="cambia-esto-en-produccion").validar_produccion()
    with pytest.raises(RuntimeError):
        Settings(entorno=prod, cookie_secure=True, secret_key="corta").validar_produccion()
    Settings(entorno=prod, cookie_secure=True, secret_key="x" * 40).validar_produccion()
    Settings(entorno="desarrollo", cookie_secure=False).validar_produccion()  # desarrollo local explícito
    with pytest.raises(RuntimeError):  # H01: sin declarar desarrollo, http no se permite
        Settings(entorno=prod, cookie_secure=False).validar_produccion()
    with pytest.raises(RuntimeError):
        Settings(entorno=prod, cookie_secure=False, secret_key="").validar_produccion()
