"""Sirve la PWA compilada (imagen única). Solo se activa si STATIC_DIR apunta a una carpeta con index.html."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response

_SIN_CACHE = {"/sw.js", "/registerSW.js", "/manifest.webmanifest", "/index.html"}


def montar(app: FastAPI, carpeta: str) -> bool:
    raiz = Path(carpeta).resolve() if carpeta else None
    if raiz is None or not (raiz / "index.html").is_file():
        return False

    @app.get("/{ruta:path}", include_in_schema=False)
    def estatico(ruta: str) -> Response:
        # Lo que cuelga de /api y no existe es un 404 de la API, no la PWA
        if ruta == "api" or ruta.startswith("api/"):
            raise HTTPException(404, "No encontrado")
        candidato = (raiz / ruta).resolve()
        # Sin salir de la carpeta (../) ni servir directorios
        if candidato.is_file() and candidato.is_relative_to(raiz):
            archivo = candidato
        else:
            archivo = raiz / "index.html"
        url = "/" + archivo.relative_to(raiz).as_posix()
        if url in _SIN_CACHE:
            cache = "no-cache"
        elif url.startswith("/assets/"):
            cache = "public, max-age=31536000, immutable"
        else:
            cache = "public, max-age=3600"
        return FileResponse(archivo, headers={"Cache-Control": cache})

    return True
