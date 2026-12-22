"""DTOs Pydantic de entrada y salida de la API."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from app.models import GrupoMuscular, Rol, TipoMeta


class Base(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth ----------


class LoginIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class UsuarioOut(Base):
    id: int
    nombre: str
    rol: Rol


# ---------- Programas ----------


class EjercicioIn(BaseModel):
    id: int | None = None
    orden: int = Field(default=1, ge=1)
    nombre: str = Field(min_length=1, max_length=100)
    series: int = Field(ge=1, le=20)
    reps_min: int = Field(ge=0, le=200)
    reps_max: int = Field(ge=0, le=200)
    rir_objetivo: int | None = Field(default=None, ge=0, le=10)
    descanso_seg: int | None = Field(default=None, ge=0, le=3600)
    notas: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _reps(self) -> "EjercicioIn":
        if self.reps_max < self.reps_min:
            raise ValueError("reps_max debe ser mayor o igual que reps_min")
        return self


class EjercicioOut(Base):
    id: int
    orden: int
    nombre: str
    series: int
    reps_min: int
    reps_max: int
    rir_objetivo: int | None
    descanso_seg: int | None
    notas: str | None


class DiaIn(BaseModel):
    id: int | None = None
    semana: int = Field(ge=1)
    numero_dia: int = Field(ge=1, le=7)
    nombre: str = Field(min_length=1, max_length=100)
    url_playlist: HttpUrl | None = None
    notas: str | None = Field(default=None, max_length=1000)
    ejercicios: list[EjercicioIn] = []

    @field_validator("url_playlist", mode="before")
    @classmethod
    def _vacio(cls, v: object) -> object:
        return None if v == "" else v


class DiaOut(Base):
    id: int
    semana: int
    numero_dia: int
    nombre: str
    url_playlist: str | None
    notas: str | None
    ejercicios: list[EjercicioOut] = []


class ProgramaIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    semanas_total: int = Field(ge=1, le=104)
    dias: list[DiaIn] = []

    @model_validator(mode="after")
    def _dias_validos(self) -> "ProgramaIn":
        vistos: set[tuple[int, int]] = set()
        for d in self.dias:
            if d.semana > self.semanas_total:
                raise ValueError(f"El día '{d.nombre}' está en la semana {d.semana}, fuera del programa")
            clave = (d.semana, d.numero_dia)
            if clave in vistos:
                raise ValueError(f"Día repetido: semana {d.semana}, día {d.numero_dia}")
            vistos.add(clave)
        return self


class ProgramaResumen(Base):
    id: int
    nombre: str
    semanas_total: int
    creado_por: int
    num_dias: int = 0


class ProgramaOut(Base):
    id: int
    nombre: str
    semanas_total: int
    creado_por: int
    dias: list[DiaOut] = []


class AsignacionIn(BaseModel):
    programa_id: int
    usuario_id: int
    fecha_inicio: date


class AsignacionOut(Base):
    id: int
    programa_id: int
    usuario_id: int
    fecha_inicio: date
    activo: bool


# ---------- Hoy / sesiones ----------


class SerieIn(BaseModel):
    # Sesión de programa: ejercicio_prescrito_id. Sesión libre: ejercicio_id (catálogo).
    ejercicio_prescrito_id: int | None = None
    ejercicio_id: int | None = None
    numero_serie: int = Field(ge=1, le=20)
    peso_kg: float | None = Field(default=None, ge=0, le=1000)
    reps: int | None = Field(default=None, ge=0, le=500)
    rir_real: int | None = Field(default=None, ge=0, le=10)
    rpe: float | None = Field(default=None, ge=1, le=10, multiple_of=0.5)

    @model_validator(mode="after")
    def _un_ejercicio(self) -> "SerieIn":
        if (self.ejercicio_prescrito_id is None) == (self.ejercicio_id is None):
            raise ValueError("Indica ejercicio_prescrito_id o ejercicio_id (uno de los dos)")
        return self

    @property
    def vacia(self) -> bool:
        return self.peso_kg is None and self.reps is None and self.rir_real is None and self.rpe is None


class SerieOut(Base):
    id: int
    ejercicio_prescrito_id: int | None
    ejercicio_id: int | None = None
    ejercicio_nombre: str = ""
    numero_serie: int
    peso_kg: float | None
    reps: int | None
    rir_real: int | None
    rpe: float | None = None


class SesionCrearIn(BaseModel):
    dia_id: int
    fecha: date | None = None


class SesionLibreIn(BaseModel):
    grupos: list[GrupoMuscular] = []
    titulo: str | None = Field(default=None, max_length=100)
    fecha: date | None = None


class SesionOut(Base):
    id: int
    usuario_id: int
    dia_id: int | None
    libre: bool = False
    titulo: str | None = None
    dia_nombre: str = ""
    semana: int = 0
    fecha: date
    completada: bool
    duracion_min: int | None
    sensacion: int | None
    notas: str | None
    xp_ganado: int
    series: list[SerieOut] = []


class FinalizarIn(BaseModel):
    duracion_min: int | None = Field(default=None, ge=0, le=600)
    sensacion: int | None = Field(default=None, ge=1, le=5)
    notas: str | None = Field(default=None, max_length=1000)


class DesgloseXPOut(BaseModel):
    base: int
    por_series: int
    bonus_todas_series: int
    bonus_peso: int
    total: int


class LogroOut(Base):
    id: int
    codigo: str
    nombre: str
    descripcion: str
    condicion: str
    desbloqueado: bool = False
    fecha: date | None = None


class NivelOut(BaseModel):
    nivel: int
    nombre: str
    xp_nivel: int
    xp_siguiente: int | None


class ProgresoOut(BaseModel):
    usuario_id: int
    xp_total: int
    nivel: NivelOut
    racha_semanas: int
    ultima_semana_cumplida: date | None
    sesiones_completadas: int


class FinalizarOut(BaseModel):
    sesion: SesionOut
    xp_ganado: int
    desglose: DesgloseXPOut
    logros_desbloqueados: list[LogroOut]
    mensaje: str
    progreso: ProgresoOut


class DiaSemanaOut(BaseModel):
    id: int
    numero_dia: int
    nombre: str
    completado: bool


EstadoHoy = Literal["entrenar", "semana_completada", "sin_asignacion", "no_iniciado", "programa_terminado"]


class HoyOut(BaseModel):
    estado: EstadoHoy
    fecha: date
    programa_id: int | None = None
    programa_nombre: str | None = None
    semanas_total: int | None = None
    semana: int | None = None
    inicio_semana: date | None = None
    fin_semana: date | None = None
    dia: DiaOut | None = None
    sesion_en_curso: SesionOut | None = None
    dias_semana: list[DiaSemanaOut] = []
    sesiones_programadas: int = 0
    sesiones_completadas_semana: int = 0
    # Sesión libre empezada y sin terminar (tiene prioridad en la pantalla Hoy)
    sesion_libre_en_curso: SesionOut | None = None


# ---------- Catálogo, última vez y música ----------


class EjercicioCatalogoOut(Base):
    id: int
    nombre: str
    grupo: GrupoMuscular
    personalizado: bool


class EjercicioCatalogoIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    grupo: GrupoMuscular


class SerieAnterior(BaseModel):
    numero_serie: int
    peso_kg: float | None
    reps: int | None
    rir_real: int | None
    rpe: float | None


class UltimaVezOut(BaseModel):
    ejercicio: str
    fecha: date
    sesion_id: int
    series: list[SerieAnterior]


class CancionOut(BaseModel):
    fecha: date
    artista: str
    titulo: str
    tipo: Literal["cancion", "playlist"]
    url: str
    mensaje: str


# ---------- Metas ----------


class MetaIn(BaseModel):
    descripcion: str = Field(min_length=1, max_length=200)
    tipo: TipoMeta
    ejercicio: str | None = Field(default=None, max_length=100)
    valor_objetivo: float = Field(gt=0)
    fecha_limite: date | None = None
    usuario_id: int | None = None  # solo admin: meta para otro usuario

    @model_validator(mode="after")
    def _ejercicio(self) -> "MetaIn":
        if self.tipo == TipoMeta.peso_ejercicio and not (self.ejercicio or "").strip():
            raise ValueError("Una meta de peso necesita el nombre del ejercicio")
        return self


class MetaPatch(BaseModel):
    descripcion: str | None = Field(default=None, min_length=1, max_length=200)
    ejercicio: str | None = Field(default=None, max_length=100)
    valor_objetivo: float | None = Field(default=None, gt=0)
    fecha_limite: date | None = None
    cumplida: bool | None = None


class MetaOut(Base):
    id: int
    usuario_id: int
    descripcion: str
    tipo: TipoMeta
    ejercicio: str | None
    valor_objetivo: float
    valor_actual: float
    fecha_limite: date | None
    cumplida: bool


# ---------- Historial ----------


class PuntoHistorial(BaseModel):
    fecha: date
    sesion_id: int
    peso_max: float | None
    reps_max_peso: int | None
    volumen: float


class HistorialEjercicioOut(BaseModel):
    ejercicio: str
    puntos: list[PuntoHistorial]


# ---------- Salud ----------

_TEXTO_SALUD = Field(default=None, max_length=1000)


class PerfilSaludIn(BaseModel):
    altura_cm: float | None = Field(default=None, ge=100, le=250)
    objetivo: str | None = Field(default=None, max_length=200)
    lesiones: str | None = _TEXTO_SALUD
    alergias: str | None = _TEXTO_SALUD
    condiciones: str | None = _TEXTO_SALUD


class PerfilSaludOut(BaseModel):
    altura_cm: float | None = None
    objetivo: str | None = None
    lesiones: str | None = None
    alergias: str | None = None
    condiciones: str | None = None


class RegistroSaludIn(BaseModel):
    fecha: date
    peso_kg: float | None = Field(default=None, ge=20, le=400)
    cintura_cm: float | None = Field(default=None, ge=30, le=250)
    fc_reposo: int | None = Field(default=None, ge=25, le=220)
    horas_sueno: float | None = Field(default=None, ge=0, le=24)
    agua_ml: int | None = Field(default=None, ge=0, le=10000)
    energia: int | None = Field(default=None, ge=1, le=5)
    dolor: int | None = Field(default=None, ge=0, le=10)
    notas: str | None = Field(default=None, max_length=1000)


class RegistroSaludOut(Base):
    id: int
    fecha: date
    peso_kg: float | None = None
    cintura_cm: float | None = None
    fc_reposo: int | None = None
    horas_sueno: float | None = None
    agua_ml: int | None = None
    energia: int | None = None
    dolor: int | None = None
    notas: str | None = None


class ResumenSaludOut(BaseModel):
    imc: float | None = None
    categoria_imc: str | None = None
    peso_actual: float | None = None
    tendencia_peso: str | None = None
    sueno_promedio_7d: float | None = None
    agua_promedio_7d: float | None = None
    fc_reposo_promedio_7d: float | None = None
    registros_7d: int = 0
    aviso: str | None = None
