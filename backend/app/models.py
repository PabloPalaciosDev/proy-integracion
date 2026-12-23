"""Modelos SQLModel (tablas)."""

from datetime import date
from enum import StrEnum

from sqlmodel import Field, SQLModel, UniqueConstraint


class Rol(StrEnum):
    admin = "admin"
    atleta = "atleta"


class GrupoMuscular(StrEnum):
    pierna = "pierna"
    gluteo = "gluteo"
    espalda = "espalda"
    pecho = "pecho"
    hombro = "hombro"
    brazos = "brazos"
    core = "core"


class TipoMeta(StrEnum):
    sesiones_totales = "sesiones_totales"
    peso_ejercicio = "peso_ejercicio"


class Usuario(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nombre: str = Field(unique=True, index=True)
    password_hash: str
    rol: Rol = Field(default=Rol.atleta)
    # Se incrementa al cerrar sesión o cambiar la contraseña: invalida todos los JWT emitidos antes
    sesion_version: int = 0


class Programa(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nombre: str
    semanas_total: int = Field(ge=1)
    creado_por: int = Field(foreign_key="usuario.id")


class Asignacion(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    programa_id: int = Field(foreign_key="programa.id", index=True)
    usuario_id: int = Field(foreign_key="usuario.id", index=True)
    fecha_inicio: date
    activo: bool = True


class DiaEntrenamiento(SQLModel, table=True):
    __tablename__ = "dia_entrenamiento"
    __table_args__ = (UniqueConstraint("programa_id", "semana", "numero_dia"),)

    id: int | None = Field(default=None, primary_key=True)
    programa_id: int = Field(foreign_key="programa.id", index=True)
    semana: int = Field(ge=1)
    numero_dia: int = Field(ge=1)
    nombre: str
    url_playlist: str | None = None
    notas: str | None = None


class EjercicioPrescrito(SQLModel, table=True):
    __tablename__ = "ejercicio_prescrito"

    id: int | None = Field(default=None, primary_key=True)
    dia_id: int = Field(foreign_key="dia_entrenamiento.id", index=True)
    orden: int = 1
    nombre: str
    series: int = Field(ge=1)
    reps_min: int = Field(ge=0)
    reps_max: int = Field(ge=0)
    rir_objetivo: int | None = None
    descanso_seg: int | None = None
    notas: str | None = None


class Ejercicio(SQLModel, table=True):
    """Catálogo de ejercicios por grupo muscular (predefinidos + los que agregue la atleta)."""

    id: int | None = Field(default=None, primary_key=True)
    nombre: str = Field(unique=True, index=True)
    grupo: GrupoMuscular = Field(index=True)
    personalizado: bool = False
    creado_por: int | None = Field(default=None, foreign_key="usuario.id")


class Sesion(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    usuario_id: int = Field(foreign_key="usuario.id", index=True)
    # Nulo en una sesión libre (sin programa)
    dia_id: int | None = Field(default=None, foreign_key="dia_entrenamiento.id", index=True)
    # Título de la sesión libre, p. ej. "Pierna y glúteo"
    titulo: str | None = None
    fecha: date = Field(index=True)
    completada: bool = False
    duracion_min: int | None = None
    sensacion: int | None = Field(default=None, ge=1, le=5)
    notas: str | None = None
    xp_ganado: int = 0


class SerieRealizada(SQLModel, table=True):
    __tablename__ = "serie_realizada"
    __table_args__ = (
        UniqueConstraint("sesion_id", "ejercicio_prescrito_id", "numero_serie"),
        UniqueConstraint("sesion_id", "ejercicio_id", "numero_serie"),
    )

    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    # Exactamente uno de los dos: ejercicio del programa o del catálogo (sesión libre)
    ejercicio_prescrito_id: int | None = Field(default=None, foreign_key="ejercicio_prescrito.id", index=True)
    ejercicio_id: int | None = Field(default=None, foreign_key="ejercicio.id", index=True)
    numero_serie: int = Field(ge=1)
    peso_kg: float | None = None
    reps: int | None = None
    rir_real: int | None = None
    rpe: float | None = None


class ProgresoUsuario(SQLModel, table=True):
    __tablename__ = "progreso_usuario"

    usuario_id: int = Field(foreign_key="usuario.id", primary_key=True)
    xp_total: int = 0
    racha_semanas: int = 0
    # Fecha de inicio de la última semana de programa cumplida
    ultima_semana_cumplida: date | None = None


class Logro(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    codigo: str = Field(unique=True, index=True)
    nombre: str
    descripcion: str
    condicion: str


class LogroUsuario(SQLModel, table=True):
    __tablename__ = "logro_usuario"

    usuario_id: int = Field(foreign_key="usuario.id", primary_key=True)
    logro_id: int = Field(foreign_key="logro.id", primary_key=True)
    fecha: date


class Meta(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    usuario_id: int = Field(foreign_key="usuario.id", index=True)
    descripcion: str
    tipo: TipoMeta
    # Solo para tipo peso_ejercicio
    ejercicio: str | None = None
    valor_objetivo: float
    valor_actual: float = 0
    fecha_limite: date | None = None
    cumplida: bool = False


class PerfilSalud(SQLModel, table=True):
    """Datos de salud estables de una persona. Los campos de texto libre se guardan cifrados."""

    __tablename__ = "perfil_salud"

    usuario_id: int = Field(foreign_key="usuario.id", primary_key=True)
    altura_cm: float | None = Field(default=None, gt=0)
    objetivo: str | None = None
    # Cifrados (ver app/cifrado.py)
    lesiones: str | None = None
    alergias: str | None = None
    condiciones: str | None = None


class RegistroSalud(SQLModel, table=True):
    """Registro diario de bienestar. Un registro por usuario y día."""

    __tablename__ = "registro_salud"
    __table_args__ = (UniqueConstraint("usuario_id", "fecha"),)

    id: int | None = Field(default=None, primary_key=True)
    usuario_id: int = Field(foreign_key="usuario.id", index=True)
    fecha: date = Field(index=True)
    peso_kg: float | None = None
    cintura_cm: float | None = None
    fc_reposo: int | None = None
    horas_sueno: float | None = None
    agua_ml: int | None = None
    energia: int | None = Field(default=None, ge=1, le=5)
    dolor: int | None = Field(default=None, ge=0, le=10)
    # Cifrado
    notas: str | None = None
