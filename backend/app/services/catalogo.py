"""Catálogo predefinido de ejercicios por grupo muscular.

Se siembra al arrancar: solo agrega los que falten (por nombre), así que se puede ampliar
esta lista sin tocar la base. La atleta también puede crear ejercicios propios.
"""

from sqlmodel import Session, select

from app.models import Ejercicio, GrupoMuscular
from app.services.metas import normalizar_ejercicio

NOMBRES_GRUPO: dict[GrupoMuscular, str] = {
    GrupoMuscular.pierna: "Pierna",
    GrupoMuscular.gluteo: "Glúteo",
    GrupoMuscular.espalda: "Espalda",
    GrupoMuscular.pecho: "Pecho",
    GrupoMuscular.hombro: "Hombro",
    GrupoMuscular.brazos: "Brazos",
    GrupoMuscular.core: "Core",
}

CATALOGO: dict[GrupoMuscular, list[str]] = {
    GrupoMuscular.pierna: [
        "Sentadilla con barra",
        "Sentadilla goblet",
        "Sentadilla hack",
        "Prensa de piernas",
        "Zancada búlgara",
        "Zancadas caminando",
        "Step-up al cajón",
        "Extensión de cuádriceps",
        "Peso muerto rumano",
        "Curl femoral tumbada",
        "Curl femoral sentada",
        "Elevación de talones",
    ],
    GrupoMuscular.gluteo: [
        "Hip thrust con barra",
        "Hip thrust en máquina",
        "Hip thrust a una pierna",
        "Puente de glúteo",
        "Patada de glúteo en polea",
        "Abducción en máquina",
        "Abducción con banda",
        "Sentadilla sumo con mancuerna",
        "Peso muerto sumo",
        "Hiperextensiones",
        "Frog pump",
    ],
    GrupoMuscular.espalda: [
        "Jalón al pecho",
        "Dominadas asistidas",
        "Remo con mancuerna",
        "Remo con barra",
        "Remo en polea baja",
        "Remo en máquina",
        "Pullover en polea",
        "Face pull",
        "Peso muerto convencional",
    ],
    GrupoMuscular.pecho: [
        "Press de banca",
        "Press de banca con mancuernas",
        "Press inclinado con mancuernas",
        "Aperturas con mancuernas",
        "Cruces en polea",
        "Press en máquina",
        "Flexiones",
    ],
    GrupoMuscular.hombro: [
        "Press militar con mancuernas",
        "Press militar con barra",
        "Press Arnold",
        "Elevaciones laterales",
        "Elevaciones laterales en polea",
        "Elevaciones frontales",
        "Pájaros (deltoide posterior)",
    ],
    GrupoMuscular.brazos: [
        "Curl de bíceps con barra",
        "Curl de bíceps alterno",
        "Curl martillo",
        "Curl en polea",
        "Extensión de tríceps en polea",
        "Press francés",
        "Patada de tríceps",
        "Fondos en banco",
    ],
    GrupoMuscular.core: [
        "Plancha",
        "Plancha lateral",
        "Dead bug",
        "Crunch en polea",
        "Elevación de piernas colgada",
        "Rueda abdominal",
        "Pallof press",
        "Russian twist",
    ],
}


def sembrar_catalogo(session: Session) -> None:
    existentes = {normalizar_ejercicio(e.nombre) for e in session.exec(select(Ejercicio)).all()}
    for grupo, nombres in CATALOGO.items():
        for nombre in nombres:
            if normalizar_ejercicio(nombre) not in existentes:
                session.add(Ejercicio(nombre=nombre, grupo=grupo))
                existentes.add(normalizar_ejercicio(nombre))
    session.commit()


def buscar_por_nombre(session: Session, nombre: str) -> Ejercicio | None:
    objetivo = normalizar_ejercicio(nombre)
    return next(
        (e for e in session.exec(select(Ejercicio)).all() if normalizar_ejercicio(e.nombre) == objetivo),
        None,
    )


def titulo_para_grupos(grupos: list[GrupoMuscular]) -> str:
    """["pierna", "gluteo"] -> "Pierna y glúteo"."""
    nombres = [NOMBRES_GRUPO[g] for g in dict.fromkeys(grupos)]
    if not nombres:
        return "Entrenamiento libre"
    texto = nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
    return texto[0] + texto[1:].lower()
