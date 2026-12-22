import os

# Configuración de test antes de importar la app
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "clave-de-test-suficientemente-larga-para-hs256"
os.environ["COOKIE_SECURE"] = "true"
os.environ["ZONA_HORARIA"] = "UTC"

from collections.abc import Iterator  # noqa: E402
from datetime import timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import Session, SQLModel, create_engine  # noqa: E402

from app.auth import hashear_password, login_limiter  # noqa: E402
from app.config import hoy  # noqa: E402
from app.db import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Rol, Usuario  # noqa: E402
from app.services.catalogo import sembrar_catalogo  # noqa: E402
from app.services.logros import sembrar_logros  # noqa: E402

PASSWORD = "secreta123"


@pytest.fixture
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        sembrar_logros(s)
        sembrar_catalogo(s)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine) -> Iterator[Session]:
    with Session(engine) as s:
        yield s


@pytest.fixture
def usuarios(session) -> dict[str, Usuario]:
    admin = Usuario(nombre="admin", rol=Rol.admin, password_hash=hashear_password(PASSWORD))
    atleta = Usuario(nombre="ana", rol=Rol.atleta, password_hash=hashear_password(PASSWORD))
    session.add_all([admin, atleta])
    session.commit()
    session.refresh(admin)
    session.refresh(atleta)
    return {"admin": admin, "atleta": atleta}


def _cliente(engine) -> TestClient:
    def _get_session() -> Iterator[Session]:
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = _get_session
    # https para que la cookie Secure se envíe de vuelta
    return TestClient(app, base_url="https://testserver")


@pytest.fixture(autouse=True)
def _reset():
    login_limiter.limpiar()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(engine, usuarios) -> TestClient:
    return _cliente(engine)


def login(c: TestClient, nombre: str) -> TestClient:
    r = c.post("/api/auth/login", json={"nombre": nombre, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def admin_client(engine, usuarios) -> TestClient:
    return login(_cliente(engine), "admin")


@pytest.fixture
def atleta_client(engine, usuarios) -> TestClient:
    return login(_cliente(engine), "ana")


PROGRAMA_EJEMPLO = {
    "nombre": "Fuerza 3 días",
    "semanas_total": 4,
    "dias": [
        {
            "semana": s,
            "numero_dia": d,
            "nombre": f"S{s} Día {d}",
            "url_playlist": "https://open.spotify.com/playlist/abc",
            "ejercicios": [
                {"orden": 1, "nombre": "Sentadilla", "series": 3, "reps_min": 8, "reps_max": 10, "rir_objetivo": 2},
                {"orden": 2, "nombre": "Hip thrust", "series": 2, "reps_min": 10, "reps_max": 12},
            ],
        }
        for s in range(1, 5)
        for d in (1, 2)
    ],
}


@pytest.fixture
def programa_asignado(admin_client, usuarios):
    """Crea el programa de ejemplo y lo asigna a la atleta empezando hoy - `dias_atras`."""

    def _crear(dias_atras: int = 0) -> dict:
        r = admin_client.post("/api/programas", json=PROGRAMA_EJEMPLO)
        assert r.status_code == 201, r.text
        programa = r.json()
        r = admin_client.post(
            "/api/asignaciones",
            json={
                "programa_id": programa["id"],
                "usuario_id": usuarios["atleta"].id,
                "fecha_inicio": (hoy() - timedelta(days=dias_atras)).isoformat(),
            },
        )
        assert r.status_code == 201, r.text
        return programa

    return _crear
