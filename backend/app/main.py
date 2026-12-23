"""Aplicación FastAPI. Documentación automática en /api/docs."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import arranque, estaticos, seguridad
from app.config import get_settings
from app.db import crear_tablas
from app.routers import auth, catalogo, programas, progreso, salud, sesiones


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    get_settings().validar_produccion()
    seguridad.configurar_logging()
    crear_tablas()
    arranque.crear_usuarios_iniciales(get_settings())
    yield


settings = get_settings()

app = FastAPI(
    title="Gym App API",
    version="0.1.0",
    description="API de la app gamificada de gimnasio. Autenticación por cookie HttpOnly.",
    # La documentación interactiva solo con ENTORNO=desarrollo: en producción no se publica
    docs_url="/api/docs" if settings.es_desarrollo else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if settings.es_desarrollo else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)

for r in (auth.router, programas.router, sesiones.router, progreso.router, catalogo.router, salud.router):
    app.include_router(r, prefix="/api")


@app.get("/api/salud", tags=["sistema"], summary="Healthcheck")
def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/health", tags=["sistema"], summary="Healthcheck para el monitoreo (paso 8 de la guía)")
@app.get("/api/health", tags=["sistema"], summary="Healthcheck (mismo contenido bajo /api)")
def health() -> dict[str, str]:
    # Sin datos internos: ni versión, ni base de datos, ni configuración
    return {"estado": "ok"}


# CSP estricta: solo recursos propios, sin scripts ni estilos en línea
_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
    "font-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)

_METODOS_CON_EFECTO = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def proteger(request: Request, call_next):
    """Defensa CSRF adicional (Origin) y cabeceras de seguridad en cada respuesta de la API."""
    if request.method in _METODOS_CON_EFECTO:
        origen = request.headers.get("origin")
        if origen and origen != "null":
            permitido = urlsplit(origen).netloc == request.headers.get("host") or origen in settings.cors_origins
        else:
            permitido = origen is None and request.headers.get("sec-fetch-site", "same-origin") != "cross-site"
        if not permitido:
            seguridad.evento(
                "csrf.bloqueado", nivel=30, ip=request.client.host if request.client else None, ruta=request.url.path
            )
            return JSONResponse({"detail": "Origen no permitido"}, status_code=403)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    if settings.cookie_secure:  # en desarrollo (http) la CSP rompería /api/docs, que usa recursos externos
        response.headers.setdefault("Content-Security-Policy", _CSP)
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(Exception)
async def error_interno(request: Request, exc: Exception) -> JSONResponse:
    """Nunca se devuelve el traceback al cliente; queda en el log del servidor."""
    seguridad.evento("error.interno", nivel=40, ruta=request.url.path, tipo=type(exc).__name__)
    return JSONResponse({"detail": "Error interno del servidor"}, status_code=500)


# Debe ir al final: la ruta comodín no puede tapar las de la API
estaticos.montar(app, settings.static_dir)
