// Tipos que reflejan los esquemas de la API (backend/app/schemas.py)

export type Rol = 'admin' | 'atleta'

export interface Usuario {
  id: number
  nombre: string
  rol: Rol
}

export interface Ejercicio {
  id: number
  orden: number
  nombre: string
  series: number
  reps_min: number
  reps_max: number
  rir_objetivo: number | null
  descanso_seg: number | null
  notas: string | null
}

export interface Dia {
  id: number
  semana: number
  numero_dia: number
  nombre: string
  url_playlist: string | null
  notas: string | null
  ejercicios: Ejercicio[]
}

export interface ProgramaResumen {
  id: number
  nombre: string
  semanas_total: number
  creado_por: number
  num_dias: number
}

export interface Programa {
  id: number
  nombre: string
  semanas_total: number
  creado_por: number
  dias: Dia[]
}

// Entrada para crear/editar (ids opcionales)
export interface EjercicioIn extends Omit<Ejercicio, 'id'> {
  id?: number
}
export interface DiaIn extends Omit<Dia, 'id' | 'ejercicios'> {
  id?: number
  ejercicios: EjercicioIn[]
}
export interface ProgramaIn {
  nombre: string
  semanas_total: number
  dias: DiaIn[]
}

export interface Asignacion {
  id: number
  programa_id: number
  usuario_id: number
  fecha_inicio: string
  activo: boolean
}

export interface Serie {
  id: number
  /** Ejercicio del programa (sesión de programa) */
  ejercicio_prescrito_id: number | null
  /** Ejercicio del catálogo (sesión libre) */
  ejercicio_id: number | null
  ejercicio_nombre: string
  numero_serie: number
  peso_kg: number | null
  reps: number | null
  rir_real: number | null
  rpe: number | null
}

/** Lleva exactamente uno de ejercicio_prescrito_id / ejercicio_id */
export interface SerieIn {
  ejercicio_prescrito_id?: number
  ejercicio_id?: number
  numero_serie: number
  peso_kg: number | null
  reps: number | null
  rir_real?: number | null
  rpe?: number | null
}

export interface Sesion {
  id: number
  usuario_id: number
  dia_id: number | null
  libre: boolean
  titulo: string | null
  dia_nombre: string
  semana: number
  fecha: string
  completada: boolean
  duracion_min: number | null
  sensacion: number | null
  notas: string | null
  xp_ganado: number
  series: Serie[]
}

export interface DiaSemana {
  id: number
  numero_dia: number
  nombre: string
  completado: boolean
}

export type EstadoHoy =
  | 'entrenar'
  | 'semana_completada'
  | 'sin_asignacion'
  | 'no_iniciado'
  | 'programa_terminado'

export interface Hoy {
  estado: EstadoHoy
  fecha: string
  programa_id: number | null
  programa_nombre: string | null
  semanas_total: number | null
  semana: number | null
  inicio_semana: string | null
  fin_semana: string | null
  dia: Dia | null
  sesion_en_curso: Sesion | null
  dias_semana: DiaSemana[]
  sesiones_programadas: number
  sesiones_completadas_semana: number
  /** Sesión libre empezada y sin terminar (tiene prioridad en Hoy) */
  sesion_libre_en_curso: Sesion | null
}

export interface Nivel {
  nivel: number
  nombre: string
  xp_nivel: number
  xp_siguiente: number | null
}

export interface Progreso {
  usuario_id: number
  xp_total: number
  nivel: Nivel
  racha_semanas: number
  ultima_semana_cumplida: string | null
  sesiones_completadas: number
}

export interface Logro {
  id: number
  codigo: string
  nombre: string
  descripcion: string
  condicion: string
  desbloqueado: boolean
  fecha: string | null
}

export interface FinalizarIn {
  duracion_min: number | null
  sensacion: number | null
  notas: string | null
}

export interface FinalizarOut {
  sesion: Sesion
  xp_ganado: number
  desglose: {
    base: number
    por_series: number
    bonus_todas_series: number
    bonus_peso: number
    total: number
  }
  logros_desbloqueados: Logro[]
  mensaje: string
  progreso: Progreso
}

export type TipoMeta = 'sesiones_totales' | 'peso_ejercicio'

export interface Meta {
  id: number
  usuario_id: number
  descripcion: string
  tipo: TipoMeta
  ejercicio: string | null
  valor_objetivo: number
  valor_actual: number
  fecha_limite: string | null
  cumplida: boolean
}

export interface MetaIn {
  descripcion: string
  tipo: TipoMeta
  ejercicio: string | null
  valor_objetivo: number
  fecha_limite: string | null
  usuario_id?: number
}

export interface PuntoHistorial {
  fecha: string
  sesion_id: number
  peso_max: number | null
  reps_max_peso: number | null
  volumen: number
}

export interface HistorialEjercicio {
  ejercicio: string
  puntos: PuntoHistorial[]
}

// ---------- Entrenamiento libre ----------

export type GrupoMuscular = 'pierna' | 'gluteo' | 'espalda' | 'pecho' | 'hombro' | 'brazos' | 'core'

export const GRUPOS: { id: GrupoMuscular; nombre: string; icono: string }[] = [
  { id: 'pierna', nombre: 'Pierna', icono: '🦵' },
  { id: 'gluteo', nombre: 'Glúteo', icono: '🍑' },
  { id: 'espalda', nombre: 'Espalda', icono: '🪽' },
  { id: 'pecho', nombre: 'Pecho', icono: '💗' },
  { id: 'hombro', nombre: 'Hombro', icono: '🏋️‍♀️' },
  { id: 'brazos', nombre: 'Brazos', icono: '💪' },
  { id: 'core', nombre: 'Core', icono: '🔥' },
]

export interface EjercicioCatalogo {
  id: number
  nombre: string
  grupo: GrupoMuscular
  personalizado: boolean
}

export interface SerieAnterior {
  numero_serie: number
  peso_kg: number | null
  reps: number | null
  rir_real: number | null
  rpe: number | null
}

export interface UltimaVez {
  ejercicio: string
  fecha: string
  sesion_id: number
  series: SerieAnterior[]
}

export interface Cancion {
  fecha: string
  artista: string
  titulo: string
  tipo: 'cancion' | 'playlist'
  url: string
  mensaje: string
}

// ---------- Salud ----------

export interface PerfilSalud {
  altura_cm: number | null
  objetivo: string | null
  lesiones: string | null
  alergias: string | null
  condiciones: string | null
}

export interface RegistroSaludIn {
  fecha: string
  peso_kg: number | null
  cintura_cm: number | null
  fc_reposo: number | null
  horas_sueno: number | null
  agua_ml: number | null
  energia: number | null
  dolor: number | null
  notas: string | null
}

export interface RegistroSalud extends RegistroSaludIn {
  id: number
}

export interface ResumenSalud {
  imc: number | null
  categoria_imc: string | null
  peso_actual: number | null
  tendencia_peso: 'sube' | 'baja' | 'estable' | null
  sueno_promedio_7d: number | null
  agua_promedio_7d: number | null
  fc_reposo_promedio_7d: number | null
  registros_7d: number
  aviso: string | null
}
