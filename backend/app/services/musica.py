"""Canción (o playlist) recomendada del día.

Rota entre Karol G, Feid, Rauw Alejandro, Bad Bunny y Taylor Swift: cada día toca un artista
distinto y, dentro de él, va cambiando la canción. Es determinista por fecha (todo el día ve la
misma) y los enlaces son búsquedas de Spotify, que siempre funcionan aunque cambie el catálogo.
Edita CANCIONES para cambiar la lista.
"""

from dataclasses import dataclass
from datetime import date
from urllib.parse import quote


@dataclass(frozen=True)
class Recomendacion:
    artista: str
    titulo: str
    tipo: str  # "cancion" | "playlist"
    mensaje: str

    @property
    def url(self) -> str:
        consulta = self.titulo if self.tipo == "playlist" else f"{self.titulo} {self.artista}"
        return f"https://open.spotify.com/search/{quote(consulta)}"


ARTISTAS = ["Karol G", "Feid", "Rauw Alejandro", "Bad Bunny", "Taylor Swift"]

CANCIONES: dict[str, list[tuple[str, str]]] = {
    "Karol G": [
        ("cancion", "Provenza"),
        ("cancion", "Bichota"),
        ("cancion", "TQG"),
        ("cancion", "MAMIII"),
        ("cancion", "Gatúbela"),
        ("playlist", "This Is Karol G"),
    ],
    "Feid": [
        ("cancion", "Normal"),
        ("cancion", "Classy 101"),
        ("cancion", "Luna"),
        ("cancion", "Feliz Cumpleaños Ferxxo"),
        ("cancion", "Hey Mor"),
        ("playlist", "This Is Feid"),
    ],
    "Rauw Alejandro": [
        ("cancion", "Todo de Ti"),
        ("cancion", "Desesperados"),
        ("cancion", "Lokera"),
        ("cancion", "Party"),
        ("playlist", "This Is Rauw Alejandro"),
    ],
    "Bad Bunny": [
        ("cancion", "Tití Me Preguntó"),
        ("cancion", "Me Porto Bonito"),
        ("cancion", "Dákiti"),
        ("cancion", "Yo Perreo Sola"),
        ("cancion", "Safaera"),
        ("cancion", "Monaco"),
        ("playlist", "This Is Bad Bunny"),
    ],
    "Taylor Swift": [
        ("cancion", "Shake It Off"),
        ("cancion", "...Ready For It?"),
        ("cancion", "Cruel Summer"),
        ("cancion", "Look What You Made Me Do"),
        ("cancion", "Bad Blood"),
        ("cancion", "Karma"),
        ("playlist", "This Is Taylor Swift"),
    ],
}

MENSAJES = [
    "Para la entrada en calor 🔥",
    "Para la serie más pesada 💪",
    "Súbele el volumen y a darle",
    "Hoy entrenas con esta",
    "La banda sonora de tu PR",
]


def recomendacion_del_dia(fecha: date) -> Recomendacion:
    n = fecha.toordinal()
    artista = ARTISTAS[n % len(ARTISTAS)]
    opciones = CANCIONES[artista]
    tipo, titulo = opciones[(n // len(ARTISTAS)) % len(opciones)]
    return Recomendacion(artista=artista, titulo=titulo, tipo=tipo, mensaje=MENSAJES[(n // 2) % len(MENSAJES)])
