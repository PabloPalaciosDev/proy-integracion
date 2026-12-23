"""Importar un programa desde una plantilla Excel (.xlsx) o CSV.

Formato: una fila por ejercicio. Columnas (encabezados sin importar mayúsculas ni tildes):

    semana | dia | nombre_dia | playlist | notas_dia | ejercicio
    series | reps_min | reps_max | rir | descanso_seg | notas

- `semana` y `dia` vacíos heredan el valor de la fila anterior (cómodo al escribir en Excel).
- `nombre_dia`, `playlist` y `notas_dia` basta con ponerlos en la primera fila de cada día.
- En lugar de `reps_min`/`reps_max` se acepta una columna `reps` con "10" u "8-12".
- `descanso_seg` acepta segundos (90) o minutos:segundos ("1:30").

El resultado es un `ProgramaIn` sin guardar: el admin lo revisa en el editor antes de crearlo.
"""

import csv
import io
import itertools
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, time

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError

from app.schemas import DiaIn, EjercicioIn, ProgramaIn

MAX_BYTES = 2 * 1024 * 1024
MAX_FILAS = 2000
# Un .xlsx es un ZIP: se limita lo que ocuparía descomprimido antes de abrirlo (bomba de descompresión)
MAX_DESCOMPRIMIDO = 20 * 1024 * 1024
MAX_ENTRADAS_ZIP = 200
MAX_COLUMNAS = 30
MAX_ERRORES = 25
# Mismo tope que ProgramaIn.semanas_total. Se comprueba aquí, antes de usar el valor como límite de un bucle
# (con 'repetir' se recorren todas las semanas): un número enorme dejaría el proceso ocupado (CWE-606).
MAX_SEMANAS = 104

COLUMNAS = [
    "semana",
    "dia",
    "nombre_dia",
    "playlist",
    "notas_dia",
    "ejercicio",
    "series",
    "reps_min",
    "reps_max",
    "rir",
    "descanso_seg",
    "notas",
]

ALIAS = {
    "numero_dia": "dia",
    "dia_numero": "dia",
    "n_dia": "dia",
    "nombre_del_dia": "nombre_dia",
    "dia_nombre": "nombre_dia",
    "url_playlist": "playlist",
    "url": "playlist",
    "notas_del_dia": "notas_dia",
    "nombre_ejercicio": "ejercicio",
    "repeticiones": "reps",
    "reps_minimas": "reps_min",
    "reps_maximas": "reps_max",
    "rir_objetivo": "rir",
    "descanso": "descanso_seg",
    "descanso_s": "descanso_seg",
    "descanso_segundos": "descanso_seg",
    "notas_ejercicio": "notas",
    "notas_del_ejercicio": "notas",
}

OBLIGATORIAS = {"semana", "dia", "ejercicio", "series"}

EJEMPLO = [
    [1, 1, "Pierna y glúteo", "https://open.spotify.com/playlist/37i9dQZF1DX76Wlfdnj7AP", "Calienta 10 min",
     "Sentadilla", 4, 8, 10, 2, 120, "Baja controlado"],
    [1, 1, "", "", "", "Hip thrust", 4, 10, 12, 2, 90, "Pausa 1 s arriba"],
    [1, 1, "", "", "", "Zancadas", 3, 12, 12, 1, 60, "12 por pierna"],
    [1, 2, "Espalda y hombro", "https://open.spotify.com/playlist/37i9dQZF1DXdxcBWuJkbcy", "",
     "Jalón al pecho", 4, 8, 12, 2, 90, ""],
    [1, 2, "", "", "", "Press militar mancuernas", 3, 8, 10, 2, 90, ""],
    [1, 2, "", "", "", "Elevaciones laterales", 3, 12, 15, 1, 60, ""],
]  # fmt: skip

INSTRUCCIONES = [
    "Una fila por ejercicio. No cambies los nombres de las columnas.",
    "semana: número de semana (1, 2, 3...). dia: número de día dentro de la semana (1 a 7).",
    "Si dejas semana o dia vacíos, se usa el valor de la fila de arriba.",
    "nombre_dia, playlist y notas_dia solo hace falta escribirlos en la primera fila de cada día.",
    "reps_min y reps_max: rango de repeticiones (si es fijo, pon el mismo número en las dos).",
    "rir: repeticiones en reserva objetivo (opcional). descanso_seg: segundos (90) o 1:30.",
    "Si solo llenas la semana 1, al importar puedes marcar 'repetir' para copiarla a todas las semanas.",
    "Después de importar podrás revisar y corregir todo antes de guardar.",
]


class ErrorImportacion(Exception):
    def __init__(self, errores: list[str]) -> None:
        super().__init__("; ".join(errores))
        self.errores = errores


# ---------- Lectura de archivos ----------


def normalizar_encabezado(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return ALIAS.get(t, t)


def _celda_a_texto(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, time):
        # Excel convierte "1:30" en 01:30:00; lo interpretamos como minutos:segundos
        return f"{v.hour}:{v.minute:02d}"
    if isinstance(v, datetime):
        return f"__fecha__{v.date().isoformat()}"
    return str(v).strip()


def leer_csv(contenido: bytes) -> list[list[str]]:
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            texto = contenido.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 decodifica casi todo
        raise ErrorImportacion(["No se pudo leer el CSV: guárdalo como UTF-8."])
    muestra = texto[:4096]
    try:
        delimitador = csv.Sniffer().sniff(muestra, delimiters=",;\t").delimiter
    except csv.Error:
        delimitador = ";" if muestra.count(";") > muestra.count(",") else ","
    return [[c.strip() for c in fila] for fila in csv.reader(io.StringIO(texto), delimiter=delimitador)]


def _verificar_zip(contenido: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            entradas = z.infolist()
    except zipfile.BadZipFile as e:
        raise ErrorImportacion(["No se pudo abrir el Excel. ¿Es un archivo .xlsx válido?"]) from e
    if len(entradas) > MAX_ENTRADAS_ZIP or sum(e.file_size for e in entradas) > MAX_DESCOMPRIMIDO:
        raise ErrorImportacion(["El Excel es demasiado grande una vez descomprimido."])


def leer_xlsx(contenido: bytes) -> list[list[str]]:
    _verificar_zip(contenido)
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as e:  # archivo corrupto o que no es xlsx
        raise ErrorImportacion(["No se pudo abrir el Excel. ¿Es un archivo .xlsx válido?"]) from e
    hoja = libro["Programa"] if "Programa" in libro.sheetnames else libro.worksheets[0]
    # Se materializan como máximo LIMITE filas (margen para filas vacías) y MAX_COLUMNAS columnas
    limite = MAX_FILAS * 2 + 1
    filas_iter = hoja.iter_rows(values_only=True, max_col=MAX_COLUMNAS)
    filas = [[_celda_a_texto(c) for c in fila] for fila in itertools.islice(filas_iter, limite + 1)]
    libro.close()
    if len(filas) > limite:
        raise ErrorImportacion([f"Demasiadas filas (máximo {MAX_FILAS})."])
    return filas


def leer_archivo(nombre_archivo: str, contenido: bytes) -> list[list[str]]:
    if len(contenido) > MAX_BYTES:
        raise ErrorImportacion(["El archivo es demasiado grande (máximo 2 MB)."])
    nombre = nombre_archivo.lower()
    if nombre.endswith(".xlsx"):
        return leer_xlsx(contenido)
    if nombre.endswith((".csv", ".txt")):
        return leer_csv(contenido)
    raise ErrorImportacion(["Formato no soportado. Usa .xlsx o .csv (los .xls antiguos no)."])


# ---------- Interpretación ----------


def _entero(valor: str, campo: str, fila: int, errores: list[str], *, opcional: bool = False) -> int | None:
    if valor == "":
        if not opcional:
            errores.append(f"Fila {fila}: falta '{campo}'.")
        return None
    if valor.startswith("__fecha__"):
        errores.append(f"Fila {fila}: Excel convirtió '{campo}' en una fecha. Escribe el número de nuevo.")
        return None
    try:
        f = float(valor.replace(",", "."))
    except ValueError:
        errores.append(f"Fila {fila}: '{campo}' debe ser un número (tiene '{valor}').")
        return None
    if not f.is_integer():
        errores.append(f"Fila {fila}: '{campo}' debe ser un número entero (tiene '{valor}').")
        return None
    return int(f)


def _reps(valor: str, fila: int, errores: list[str]) -> tuple[int, int] | None:
    if valor.startswith("__fecha__"):
        errores.append(f"Fila {fila}: Excel convirtió 'reps' en una fecha. Usa reps_min y reps_max.")
        return None
    m = re.fullmatch(r"(\d+)\s*(?:(?:-|–|a|/)\s*(\d+))?", valor.strip().lower())
    if not m:
        errores.append(f"Fila {fila}: 'reps' debe ser como 10 u 8-12 (tiene '{valor}').")
        return None
    mn = int(m.group(1))
    return mn, int(m.group(2) or mn)


def _descanso(valor: str, fila: int, errores: list[str]) -> int | None:
    if valor == "":
        return None
    m = re.fullmatch(r"(\d+):(\d{1,2})", valor)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    return _entero(valor, "descanso_seg", fila, errores)


@dataclass
class _DiaAcumulado:
    semana: int
    numero_dia: int
    nombre: str = ""
    playlist: str = ""
    notas: str = ""
    ejercicios: list[EjercicioIn] = field(default_factory=list)


def interpretar_filas(
    filas: list[list[str]],
    nombre: str,
    semanas_total: int | None = None,
    repetir: bool = False,
) -> ProgramaIn:
    """Convierte filas (la primera con encabezados) en un ProgramaIn validado."""
    filas = [f for f in filas if any(c.strip() for c in f)]
    if not filas:
        raise ErrorImportacion(["El archivo está vacío."])
    if len(filas) > MAX_FILAS + 1:
        raise ErrorImportacion([f"Demasiadas filas (máximo {MAX_FILAS})."])

    encabezados = [normalizar_encabezado(h) for h in filas[0]]
    faltan = OBLIGATORIAS - set(encabezados)
    tiene_reps = "reps" in encabezados or {"reps_min", "reps_max"} <= set(encabezados)
    if faltan or not tiene_reps:
        nombres = sorted(faltan) + ([] if tiene_reps else ["reps_min/reps_max"])
        raise ErrorImportacion([f"Faltan columnas: {', '.join(nombres)}. Descarga la plantilla para ver el formato."])

    errores: list[str] = []
    dias: dict[tuple[int, int], _DiaAcumulado] = {}
    semana_prev: int | None = None
    dia_prev: int | None = None

    for i, crudo in enumerate(filas[1:], start=2):
        fila = {encabezados[j]: (crudo[j] if j < len(crudo) else "") for j in range(len(encabezados))}
        semana = _entero(fila["semana"], "semana", i, errores, opcional=True) if fila["semana"] else semana_prev
        dia = _entero(fila["dia"], "dia", i, errores, opcional=True) if fila["dia"] else dia_prev
        if semana is None or dia is None:
            if fila["semana"] == "" or fila["dia"] == "":
                errores.append(f"Fila {i}: falta 'semana' o 'dia'.")
            continue
        semana_prev, dia_prev = semana, dia
        if not 1 <= semana <= MAX_SEMANAS or not 1 <= dia <= 7:
            errores.append(f"Fila {i}: semana debe estar entre 1 y {MAX_SEMANAS} y dia entre 1 y 7.")
            continue

        acumulado = dias.setdefault((semana, dia), _DiaAcumulado(semana=semana, numero_dia=dia))
        acumulado.nombre = acumulado.nombre or fila.get("nombre_dia", "")
        acumulado.playlist = acumulado.playlist or fila.get("playlist", "")
        acumulado.notas = acumulado.notas or fila.get("notas_dia", "")

        nombre_ej = fila["ejercicio"].strip()
        if not nombre_ej:
            continue  # fila solo con datos del día
        series = _entero(fila["series"], "series", i, errores)
        if "reps_min" in fila and fila["reps_min"] != "":
            mn = _entero(fila["reps_min"], "reps_min", i, errores)
            mx = _entero(fila.get("reps_max", ""), "reps_max", i, errores, opcional=True)
            reps = (mn, mx if mx is not None else mn) if mn is not None else None
        elif fila.get("reps", "") != "":
            reps = _reps(fila["reps"], i, errores)
        else:
            errores.append(f"Fila {i}: faltan las repeticiones (reps_min y reps_max).")
            reps = None
        rir = _entero(fila.get("rir", ""), "rir", i, errores, opcional=True)
        descanso = _descanso(fila.get("descanso_seg", ""), i, errores)
        if series is None or reps is None:
            continue
        try:
            acumulado.ejercicios.append(
                EjercicioIn(
                    orden=len(acumulado.ejercicios) + 1,
                    nombre=nombre_ej,
                    series=series,
                    reps_min=reps[0],
                    reps_max=reps[1],
                    rir_objetivo=rir,
                    descanso_seg=descanso,
                    notas=fila.get("notas", "") or None,
                )
            )
        except ValidationError as e:
            errores.append(f"Fila {i}: {_mensaje_validacion(e)}")
        if len(errores) >= MAX_ERRORES:
            break

    if errores:
        raise ErrorImportacion(errores[:MAX_ERRORES])
    if not dias:
        raise ErrorImportacion(["No se encontró ningún ejercicio."])

    semanas_archivo = sorted({s for s, _ in dias})
    total = semanas_total or max(semanas_archivo)
    if not 1 <= total <= MAX_SEMANAS:
        raise ErrorImportacion([f"El programa debe tener entre 1 y {MAX_SEMANAS} semanas."])
    if repetir:
        # Las semanas sin días copian, en ciclo, las semanas que sí trae el archivo
        for s in range(1, total + 1):
            if s in semanas_archivo:
                continue
            origen = semanas_archivo[(s - 1) % len(semanas_archivo)]
            for (so, d), dia_origen in list(dias.items()):
                if so == origen:
                    dias[(s, d)] = _DiaAcumulado(
                        semana=s,
                        numero_dia=d,
                        nombre=dia_origen.nombre,
                        playlist=dia_origen.playlist,
                        notas=dia_origen.notas,
                        ejercicios=[e.model_copy() for e in dia_origen.ejercicios],
                    )

    try:
        return ProgramaIn(
            nombre=nombre.strip() or "Programa importado",
            semanas_total=total,
            dias=[
                DiaIn(
                    semana=d.semana,
                    numero_dia=d.numero_dia,
                    nombre=d.nombre or f"Día {d.numero_dia}",
                    url_playlist=d.playlist or None,
                    notas=d.notas or None,
                    ejercicios=d.ejercicios,
                )
                for d in sorted(dias.values(), key=lambda x: (x.semana, x.numero_dia))
            ],
        )
    except ValidationError as e:
        raise ErrorImportacion([_mensaje_validacion(e)]) from e


def _mensaje_validacion(e: ValidationError) -> str:
    err = e.errors()[0]
    campo = ".".join(str(p) for p in err["loc"] if not isinstance(p, int))
    msg = str(err["msg"]).removeprefix("Value error, ")
    if "url" in campo:
        return f"la playlist no es una URL válida ({msg})"
    return f"{campo}: {msg}" if campo else msg


# ---------- Plantillas ----------


def plantilla_csv() -> bytes:
    """CSV con ';' y BOM: Excel en español lo abre en columnas sin preguntar."""
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(COLUMNAS)
    escritor.writerows(EJEMPLO)
    return ("﻿" + salida.getvalue()).encode("utf-8")


def plantilla_xlsx() -> bytes:
    libro = Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Programa"
    hoja.append(COLUMNAS)
    for fila in EJEMPLO:
        hoja.append(fila)
    rosa = PatternFill("solid", fgColor="FF3D9A")
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = rosa
        celda.alignment = Alignment(horizontal="center")
    anchos = [8, 6, 22, 40, 20, 28, 8, 10, 10, 6, 14, 24]
    for j, ancho in enumerate(anchos, start=1):
        hoja.column_dimensions[get_column_letter(j)].width = ancho
    hoja.freeze_panes = "A2"

    ayuda = libro.create_sheet("Instrucciones")
    ayuda.column_dimensions["A"].width = 100
    ayuda.append(["Cómo llenar la plantilla"])
    ayuda["A1"].font = Font(bold=True, size=14, color="D6246E")
    for linea in INSTRUCCIONES:
        ayuda.append([linea])

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
