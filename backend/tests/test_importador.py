import io

import pytest
from openpyxl import Workbook

from app.services import importador
from app.services.importador import ErrorImportacion, interpretar_filas, leer_archivo

ENCABEZADOS = ["Semana", "Día", "Nombre día", "Playlist", "Notas día", "Ejercicio", "Series", "Reps mín", "Reps máx",
               "RIR", "Descanso (seg)", "Notas"]  # fmt: skip


def _filas(*datos: list) -> list[list[str]]:
    return [ENCABEZADOS, *[[str(c) for c in d] for d in datos]]


def test_interpreta_y_agrupa_por_dia():
    p = interpretar_filas(
        _filas(
            [1, 1, "Pierna", "https://open.spotify.com/x", "", "Sentadilla", 4, 8, 10, 2, 120, ""],
            ["", "", "", "", "", "Hip thrust", 3, 12, 12, "", "1:30", "pausa"],
            [1, 2, "Espalda", "", "", "Remo", 3, 10, 10, 1, 60, ""],
        ),
        "Mi programa",
    )
    assert p.nombre == "Mi programa"
    assert p.semanas_total == 1
    assert [d.nombre for d in p.dias] == ["Pierna", "Espalda"]
    pierna = p.dias[0]
    assert str(pierna.url_playlist).startswith("https://open.spotify.com/x")
    assert [e.nombre for e in pierna.ejercicios] == ["Sentadilla", "Hip thrust"]
    hip = pierna.ejercicios[1]
    assert (hip.reps_min, hip.reps_max, hip.rir_objetivo, hip.descanso_seg, hip.orden) == (12, 12, None, 90, 2)


def test_columna_reps_con_rango():
    filas = [
        ["semana", "dia", "ejercicio", "series", "reps"],
        ["1", "1", "Curl", "3", "8-12"],
        ["", "", "Press", "3", "10"],
    ]
    p = interpretar_filas(filas, "x")
    assert [(e.reps_min, e.reps_max) for e in p.dias[0].ejercicios] == [(8, 12), (10, 10)]


def test_repetir_semanas():
    p = interpretar_filas(
        _filas(
            [1, 1, "A", "", "", "Sentadilla", 3, 8, 10, "", "", ""],
            [2, 1, "B", "", "", "Peso muerto", 3, 5, 5, "", "", ""],
        ),
        "x",
        semanas_total=5,
        repetir=True,
    )
    assert p.semanas_total == 5
    assert [(d.semana, d.nombre) for d in p.dias] == [(1, "A"), (2, "B"), (3, "A"), (4, "B"), (5, "A")]


def test_sin_repetir_solo_semanas_del_archivo():
    p = interpretar_filas(_filas([1, 1, "A", "", "", "Sentadilla", 3, 8, 10, "", "", ""]), "x", semanas_total=4)
    assert p.semanas_total == 4
    assert len(p.dias) == 1


def test_errores_por_fila():
    with pytest.raises(ErrorImportacion) as e:
        interpretar_filas(
            _filas(
                [1, 1, "A", "", "", "Sentadilla", "tres", 8, 10, "", "", ""],
                [1, 9, "A", "", "", "Press", 3, 8, 10, "", "", ""],
                [1, 1, "A", "", "", "Remo", 3, 12, 8, "", "", ""],
            ),
            "x",
        )
    texto = " | ".join(e.value.errores)
    assert "Fila 2" in texto and "series" in texto
    assert "Fila 3" in texto
    assert "Fila 4" in texto and "reps_max" in texto


def test_faltan_columnas():
    with pytest.raises(ErrorImportacion) as e:
        interpretar_filas([["semana", "ejercicio"], ["1", "x"]], "x")
    assert "Faltan columnas" in e.value.errores[0]


def test_playlist_invalida():
    with pytest.raises(ErrorImportacion) as e:
        interpretar_filas(_filas([1, 1, "A", "no-es-url", "", "Sentadilla", 3, 8, 10, "", "", ""]), "x")
    assert "playlist" in e.value.errores[0]


@pytest.mark.parametrize("separador", [";", ",", "\t"])
def test_csv_con_distintos_separadores(separador):
    texto = separador.join(["semana", "dia", "ejercicio", "series", "reps_min", "reps_max"]) + "\n"
    texto += separador.join(["1", "1", "Sentadilla", "4", "8", "10"]) + "\n"
    filas = leer_archivo("p.csv", texto.encode("utf-8-sig"))
    p = interpretar_filas(filas, "x")
    assert p.dias[0].ejercicios[0].series == 4


def test_csv_en_cp1252():
    texto = "semana;dia;nombre_dia;ejercicio;series;reps_min;reps_max\n1;1;Glúteo;Puente;3;10;12\n"
    p = interpretar_filas(leer_archivo("p.csv", texto.encode("cp1252")), "x")
    assert p.dias[0].nombre == "Glúteo"


def test_excel_con_numeros_y_hora():
    from datetime import time

    libro = Workbook()
    hoja = libro.active
    hoja.append(["semana", "dia", "ejercicio", "series", "reps_min", "reps_max", "descanso_seg"])
    hoja.append([1.0, 1, "Sentadilla", 4, 8, 10, time(1, 30)])  # "1:30" que Excel convirtió en hora
    buf = io.BytesIO()
    libro.save(buf)
    p = interpretar_filas(leer_archivo("p.xlsx", buf.getvalue()), "x")
    assert p.dias[0].ejercicios[0].descanso_seg == 90


@pytest.mark.parametrize(
    ("nombre", "generar"), [("p.xlsx", importador.plantilla_xlsx), ("p.csv", importador.plantilla_csv)]
)
def test_plantillas_se_importan_sin_errores(nombre, generar):
    p = interpretar_filas(leer_archivo(nombre, generar()), "Plantilla", semanas_total=4, repetir=True)
    assert p.semanas_total == 4
    assert len(p.dias) == 8
    assert p.dias[0].ejercicios[0].nombre == "Sentadilla"


def test_formato_no_soportado():
    with pytest.raises(ErrorImportacion):
        leer_archivo("p.xls", b"xx")
    with pytest.raises(ErrorImportacion):
        leer_archivo("p.xlsx", b"no es un zip")


# ---------- Endpoints ----------


def test_endpoint_importar_y_crear(admin_client):
    r = admin_client.post(
        "/api/programas/importar",
        files={"archivo": ("Fuerza verano.csv", importador.plantilla_csv(), "text/csv")},
        data={"semanas_total": "2", "repetir": "true"},
    )
    assert r.status_code == 200, r.text
    vista = r.json()
    assert vista["nombre"] == "Fuerza verano"
    assert len(vista["dias"]) == 4
    # No se guardó nada todavía
    assert admin_client.get("/api/programas").json() == []
    # La vista previa se puede guardar tal cual
    assert admin_client.post("/api/programas", json=vista).status_code == 201


def test_endpoint_importar_errores(admin_client):
    r = admin_client.post(
        "/api/programas/importar",
        files={"archivo": ("p.csv", b"semana;dia;ejercicio;series;reps\n1;1;Sentadilla;x;10\n", "text/csv")},
    )
    assert r.status_code == 422
    assert "Fila 2" in r.json()["detail"]["errores"][0]


def test_endpoint_plantilla(admin_client):
    r = admin_client.get("/api/programas/plantilla?formato=xlsx")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"
    assert "attachment" in r.headers["content-disposition"]
    r = admin_client.get("/api/programas/plantilla?formato=csv")
    assert r.content.startswith("﻿semana;".encode())


def test_atleta_no_puede_importar(atleta_client):
    r = atleta_client.post(
        "/api/programas/importar", files={"archivo": ("p.csv", importador.plantilla_csv(), "text/csv")}
    )
    assert r.status_code == 403
    assert atleta_client.get("/api/programas/plantilla").status_code == 403


# ---------- SonarQube pythonsecurity:S6680: límite de bucle controlado por el usuario ----------


def test_semana_enorme_en_el_archivo_se_rechaza_sin_recorrerla():
    fila = [10**9, 1, "A", "", "", "Sentadilla", 3, 8, 10, "", "", ""]
    with pytest.raises(ErrorImportacion) as e:
        interpretar_filas(_filas(fila), "x", repetir=True)
    assert "entre 1 y 104" in e.value.errores[0]


@pytest.mark.parametrize("semanas", [105, 10**9])
def test_semanas_total_fuera_de_rango_se_rechaza_antes_de_repetir(semanas):
    fila = [1, 1, "A", "", "", "Sentadilla", 3, 8, 10, "", "", ""]
    with pytest.raises(ErrorImportacion):
        interpretar_filas(_filas(fila), "x", semanas_total=semanas, repetir=True)
