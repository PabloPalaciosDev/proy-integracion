// Cliente HTTP tipado. Usa la cookie HttpOnly (mismo origen: proxy de Vite en desarrollo, FastAPI en producción).
import type {
  Asignacion,
  Cancion,
  EjercicioCatalogo,
  FinalizarIn,
  FinalizarOut,
  GrupoMuscular,
  HistorialEjercicio,
  Hoy,
  Logro,
  Meta,
  MetaIn,
  PerfilSalud,
  Programa,
  ProgramaIn,
  ProgramaResumen,
  Progreso,
  RegistroSalud,
  RegistroSaludIn,
  ResumenSalud,
  SerieIn,
  Sesion,
  UltimaVez,
  Usuario,
} from './types'

export class ApiError extends Error {
  status: number
  /** Errores detallados (p. ej. por fila al importar un programa) */
  detalles: string[]
  constructor(status: number, message: string, detalles: string[] = []) {
    super(message)
    this.status = status
    this.detalles = detalles
  }
}

function detallesDeError(cuerpo: unknown): string[] {
  if (cuerpo && typeof cuerpo === 'object' && 'detail' in cuerpo) {
    const detail = (cuerpo as { detail: unknown }).detail
    if (detail && typeof detail === 'object' && 'errores' in detail) {
      const errores = (detail as { errores: unknown }).errores
      if (Array.isArray(errores)) return errores.map(String)
    }
  }
  return []
}

function mensajeDeError(status: number, cuerpo: unknown): string {
  if (cuerpo && typeof cuerpo === 'object' && 'detail' in cuerpo) {
    const detail = (cuerpo as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      const primero = detail[0] as { msg?: string }
      return (primero.msg ?? 'Datos inválidos').replace(/^Value error, /, '')
    }
  }
  if (status === 0) return 'Sin conexión'
  return `Error ${status}`
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const esForm = body instanceof FormData
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      // Con FormData el navegador pone el Content-Type multipart con su boundary
      headers: body !== undefined && !esForm ? { 'Content-Type': 'application/json' } : undefined,
      body: body === undefined ? undefined : esForm ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Sin conexión. Revisa tu internet.')
  }
  if (res.status === 204) return undefined as T
  const cuerpo: unknown = await res.json().catch(() => null)
  if (!res.ok) {
    const detalles = detallesDeError(cuerpo)
    const mensaje = detalles.length > 0 ? 'El archivo tiene errores' : mensajeDeError(res.status, cuerpo)
    throw new ApiError(res.status, mensaje, detalles)
  }
  return cuerpo as T
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  }
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  // Auth
  login: (nombre: string, password: string) =>
    request<Usuario>('POST', '/auth/login', { nombre, password }),
  logout: () => request<void>('POST', '/auth/logout'),
  me: () => request<Usuario>('GET', '/auth/me'),

  // Programas (admin)
  programas: () => request<ProgramaResumen[]>('GET', '/programas'),
  programa: (id: number) => request<Programa>('GET', `/programas/${id}`),
  crearPrograma: (p: ProgramaIn) => request<Programa>('POST', '/programas', p),
  editarPrograma: (id: number, p: ProgramaIn) => request<Programa>('PUT', `/programas/${id}`, p),
  borrarPrograma: (id: number) => request<void>('DELETE', `/programas/${id}`),
  importarPrograma: (archivo: File, opciones: { nombre: string; semanas: number | null; repetir: boolean }) => {
    const form = new FormData()
    form.append('archivo', archivo)
    form.append('nombre', opciones.nombre)
    if (opciones.semanas) form.append('semanas_total', String(opciones.semanas))
    form.append('repetir', String(opciones.repetir))
    return request<ProgramaIn>('POST', '/programas/importar', form)
  },
  urlPlantilla: (formato: 'xlsx' | 'csv') => `/api/programas/plantilla?formato=${formato}`,
  asignar: (programa_id: number, usuario_id: number, fecha_inicio: string) =>
    request<Asignacion>('POST', '/asignaciones', { programa_id, usuario_id, fecha_inicio }),
  asignaciones: () => request<Asignacion[]>('GET', '/asignaciones'),
  atletas: () => request<Usuario[]>('GET', '/usuarios'),

  // Entrenamiento
  hoy: (diaId?: number, usuarioId?: number) =>
    request<Hoy>('GET', `/hoy${qs({ dia_id: diaId, usuario_id: usuarioId })}`),
  crearSesion: (dia_id: number) => request<Sesion>('POST', '/sesiones', { dia_id }),
  /** Crea una sesión libre o devuelve la que está en curso */
  crearSesionLibre: (grupos: GrupoMuscular[]) => request<Sesion>('POST', '/sesiones/libre', { grupos }),
  descartarSesion: (id: number) => request<void>('DELETE', `/sesiones/${id}`),
  guardarSeries: (id: number, series: SerieIn[]) =>
    request<Sesion>('PUT', `/sesiones/${id}/series`, series),
  finalizar: (id: number, datos: FinalizarIn) =>
    request<FinalizarOut>('POST', `/sesiones/${id}/finalizar`, datos),
  sesiones: (p: { desde?: string; hasta?: string; usuarioId?: number } = {}) =>
    request<Sesion[]>('GET', `/sesiones${qs({ desde: p.desde, hasta: p.hasta, usuario_id: p.usuarioId })}`),

  // Salud
  perfilSalud: (usuarioId?: number) => request<PerfilSalud>('GET', `/salud/perfil${qs({ usuario_id: usuarioId })}`),
  guardarPerfilSalud: (p: PerfilSalud) => request<PerfilSalud>('PUT', '/salud/perfil', p),
  registrosSalud: (usuarioId?: number) =>
    request<RegistroSalud[]>('GET', `/salud/registros${qs({ usuario_id: usuarioId })}`),
  guardarRegistroSalud: (r: RegistroSaludIn) => request<RegistroSalud>('POST', '/salud/registros', r),
  borrarRegistroSalud: (id: number) => request<void>('DELETE', `/salud/registros/${id}`),
  resumenSalud: (usuarioId?: number) => request<ResumenSalud>('GET', `/salud/resumen${qs({ usuario_id: usuarioId })}`),

  // Progreso
  progreso: (usuarioId?: number) => request<Progreso>('GET', `/progreso${qs({ usuario_id: usuarioId })}`),
  logros: (usuarioId?: number) => request<Logro[]>('GET', `/logros${qs({ usuario_id: usuarioId })}`),
  metas: (usuarioId?: number) => request<Meta[]>('GET', `/metas${qs({ usuario_id: usuarioId })}`),
  crearMeta: (m: MetaIn) => request<Meta>('POST', '/metas', m),
  editarMeta: (id: number, m: Partial<MetaIn> & { cumplida?: boolean }) =>
    request<Meta>('PATCH', `/metas/${id}`, m),
  ultimaVez: (nombres: string[], excluirSesion?: number) => {
    const p = new URLSearchParams()
    for (const n of nombres) p.append('nombres', n)
    if (excluirSesion) p.set('excluir_sesion', String(excluirSesion))
    return request<UltimaVez[]>('GET', `/ejercicios/ultima-vez?${p.toString()}`)
  },
  ejercicios: (usuarioId?: number) =>
    request<string[]>('GET', `/ejercicios${qs({ usuario_id: usuarioId })}`),
  historial: (nombre: string, usuarioId?: number) =>
    request<HistorialEjercicio>(
      'GET',
      `/ejercicios/${encodeURIComponent(nombre)}/historial${qs({ usuario_id: usuarioId })}`,
    ),

  // Catálogo y música
  catalogo: () => request<EjercicioCatalogo[]>('GET', '/catalogo'),
  crearEjercicio: (nombre: string, grupo: GrupoMuscular) =>
    request<EjercicioCatalogo>('POST', '/catalogo', { nombre, grupo }),
  cancionDelDia: () => request<Cancion>('GET', '/musica/hoy'),
}
