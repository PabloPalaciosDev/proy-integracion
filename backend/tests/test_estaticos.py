"""Imagen única: la API sirve la PWA sin tapar /api ni salir de su carpeta."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import estaticos


@pytest.fixture
def web(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>pwa</html>")
    (tmp_path / "sw.js").write_text("//sw")
    (tmp_path / "assets" / "app.js").write_text("//js")
    (tmp_path.parent / "secreto.txt").write_text("no debe salir")
    app = FastAPI()

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    assert estaticos.montar(app, str(tmp_path))
    return TestClient(app)


def test_sin_carpeta_no_monta():
    assert estaticos.montar(FastAPI(), "") is False
    assert estaticos.montar(FastAPI(), "/no/existe") is False


def test_sirve_index_y_fallback_spa(web):
    assert "pwa" in web.get("/").text
    assert "pwa" in web.get("/semana").text  # ruta del router de React


def test_cache_por_tipo(web):
    assert web.get("/sw.js").headers["cache-control"] == "no-cache"
    assert "immutable" in web.get("/assets/app.js").headers["cache-control"]


def test_api_no_se_tapa(web):
    assert web.get("/api/ping").json() == {"ok": True}
    assert web.get("/api/no-existe").status_code == 404
    assert web.get("/api/no-existe").headers["content-type"].startswith("application/json")


def test_no_sale_de_la_carpeta(web):
    for ruta in ("/../secreto.txt", "/%2e%2e/secreto.txt", "/..%2fsecreto.txt"):
        r = web.get(ruta)
        assert "no debe salir" not in r.text
