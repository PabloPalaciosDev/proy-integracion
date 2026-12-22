import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api/client'
import type { EjercicioCatalogo, FinalizarOut, GrupoMuscular, SerieAnterior, SerieIn, Sesion } from '../api/types'
import { GRUPOS } from '../api/types'
import { claveBorradorLibre, claveInicio, escribirLS, leerLS } from '../almacen'
import { useOnline } from '../hooks/useOnline'
import { formatFecha, numeroONull } from '../utils'
import { CancionDelDia } from './CancionDelDia'
import { Celebracion } from './Celebracion'
import { IndicadorGuardado, PanelFinalizar, type EstadoGuardado } from './PanelFinalizar'
import { ResumenUltimaVez } from './UltimaVez'

interface Valor {
  peso: string
  reps: string
  rpe: string
}
type Valores = Record<string, Valor>

interface EjercicioSesion {
  id: number
  nombre: string
}

/** Estado local de la sesión libre; se guarda en el teléfono para no perder nada sin conexión. */
interface Borrador {
  ejercicios: EjercicioSesion[]
  valores: Valores
  numSeries: Record<number, number>
  grupos: GrupoMuscular[]
}

const VACIO: Valor = { peso: '', reps: '', rpe: '' }
const SERIES_POR_DEFECTO = 3
const MAX_SERIES = 20
const clave = (ejId: number, n: number) => `${ejId}-${n}`

/** RPE válido: de 1 a 10 en medios puntos (vacío también vale). */
function rpeValido(v: string): boolean {
  const n = numeroONull(v)
  if (v.trim() === '') return true
  return n !== null && n >= 1 && n <= 10 && Number.isInteger(n * 2)
}

function borradorInicial(sesion: Sesion): Borrador {
  const ejercicios: EjercicioSesion[] = []
  const valores: Valores = {}
  const numSeries: Record<number, number> = {}
  for (const s of sesion.series) {
    if (s.ejercicio_id === null) continue
    if (!ejercicios.some((e) => e.id === s.ejercicio_id)) {
      ejercicios.push({ id: s.ejercicio_id, nombre: s.ejercicio_nombre })
    }
    valores[clave(s.ejercicio_id, s.numero_serie)] = {
      peso: s.peso_kg?.toString() ?? '',
      reps: s.reps?.toString() ?? '',
      rpe: s.rpe?.toString() ?? '',
    }
    numSeries[s.ejercicio_id] = Math.max(numSeries[s.ejercicio_id] ?? SERIES_POR_DEFECTO, s.numero_serie)
  }
  // El borrador del teléfono es lo más reciente (incluye ejercicios aún sin series)
  const local = leerLS<Borrador>(claveBorradorLibre(sesion.id))
  return local ?? { ejercicios, valores, numSeries, grupos: [] }
}

export function EntrenamientoLibre({ sesion }: { sesion: Sesion }) {
  const qc = useQueryClient()
  const online = useOnline()
  const [b, setB] = useState<Borrador>(() => borradorInicial(sesion))
  const [tocadas, setTocadas] = useState<Set<string>>(() => new Set(Object.keys(b.valores)))
  const [version, setVersion] = useState(0)
  const [guardado, setGuardado] = useState<EstadoGuardado>('ok')
  const [selector, setSelector] = useState(false)
  const [panelFin, setPanelFin] = useState(false)
  const [resultado, setResultado] = useState<FinalizarOut | null>(null)
  const versionGuardada = useRef(0)

  useEffect(() => {
    if (!leerLS(claveInicio(sesion.id))) escribirLS(claveInicio(sesion.id), Date.now())
  }, [sesion.id])

  const nombres = b.ejercicios.map((e) => e.nombre)
  const ultima = useQuery({
    queryKey: ['ultima-vez', nombres],
    queryFn: () => api.ultimaVez(nombres),
    enabled: nombres.length > 0,
    staleTime: 5 * 60_000,
    placeholderData: (prev) => prev,
  })
  const ultimaPorNombre = useMemo(() => new Map((ultima.data ?? []).map((u) => [u.ejercicio, u])), [ultima.data])

  /** Cambia el estado local, lo guarda en el teléfono y programa el autoguardado. */
  function actualizar(cambio: (prev: Borrador) => Borrador, claves: string[] = []) {
    setB((prev) => {
      const nuevo = cambio(prev)
      escribirLS(claveBorradorLibre(sesion.id), nuevo)
      return nuevo
    })
    if (claves.length > 0) {
      setTocadas((prev) => {
        const s = new Set(prev)
        for (const k of claves) s.add(k)
        return s
      })
      setVersion((x) => x + 1)
      setGuardado('pendiente')
    }
  }

  const construirSeries = useCallback((): SerieIn[] => {
    return [...tocadas].map((k) => {
      const [ej, n] = k.split('-').map(Number)
      const v = b.valores[k] ?? VACIO
      return {
        ejercicio_id: ej,
        numero_serie: n,
        peso_kg: numeroONull(v.peso),
        reps: numeroONull(v.reps),
        rpe: rpeValido(v.rpe) ? numeroONull(v.rpe) : null,
      }
    })
  }, [tocadas, b.valores])

  const guardar = useCallback(async (): Promise<boolean> => {
    const v = version
    setGuardado('guardando')
    try {
      await api.guardarSeries(sesion.id, construirSeries())
      versionGuardada.current = Math.max(versionGuardada.current, v)
      if (versionGuardada.current >= v) setGuardado('ok')
      return true
    } catch {
      setGuardado('error')
      return false
    }
  }, [sesion.id, version, construirSeries])

  useEffect(() => {
    if (version === 0 || version <= versionGuardada.current || !online) return
    const t = window.setTimeout(() => void guardar(), 800)
    return () => window.clearTimeout(t)
  }, [version, online, guardar])

  function cambiar(ejId: number, n: number, campo: keyof Valor, valor: string) {
    const k = clave(ejId, n)
    actualizar((p) => ({ ...p, valores: { ...p.valores, [k]: { ...(p.valores[k] ?? VACIO), [campo]: valor } } }), [k])
  }

  function agregarEjercicio(e: EjercicioCatalogo) {
    setSelector(false)
    actualizar((p) =>
      p.ejercicios.some((x) => x.id === e.id) ? p : { ...p, ejercicios: [...p.ejercicios, { id: e.id, nombre: e.nombre }] },
    )
  }

  function series(ejId: number) {
    return b.numSeries[ejId] ?? SERIES_POR_DEFECTO
  }

  function agregarSerie(ejId: number) {
    actualizar((p) => ({ ...p, numSeries: { ...p.numSeries, [ejId]: Math.min(MAX_SERIES, series(ejId) + 1) } }))
  }

  /** Quita la última serie (o el ejercicio entero); lo que se quita se borra también del servidor. */
  function quitar(ejId: number, todo: boolean) {
    const total = series(ejId)
    const desde = todo ? 1 : total
    const claves = Array.from({ length: total - desde + 1 }, (_, i) => clave(ejId, desde + i))
    const conDatos = claves.filter((k) => b.valores[k])
    actualizar((p) => {
      const valores = { ...p.valores }
      for (const k of claves) delete valores[k]
      if (todo) {
        const numSeries = { ...p.numSeries }
        delete numSeries[ejId]
        return { ...p, valores, numSeries, ejercicios: p.ejercicios.filter((e) => e.id !== ejId) }
      }
      return { ...p, valores, numSeries: { ...p.numSeries, [ejId]: Math.max(1, total - 1) } }
    }, conDatos)
  }

  const descartar = useMutation({
    mutationFn: () => api.descartarSesion(sesion.id),
    onSuccess: async () => {
      escribirLS(claveBorradorLibre(sesion.id), null)
      escribirLS(claveInicio(sesion.id), null)
      await qc.invalidateQueries({ queryKey: ['hoy'] })
    },
  })

  const seriesHechas = Object.values(b.valores).filter((v) => v.reps.trim() !== '').length
  const titulo = sesion.titulo || 'Entrenamiento libre'

  return (
    <div className="pagina">
      <header className="cabecera-dia">
        <p className="sobretitulo">Entrenamiento libre · {formatFecha(sesion.fecha)}</p>
        <h1 className="titulo-grande">{titulo}</h1>
        <CancionDelDia compacta />
        <span className="muted pequeño">
          {seriesHechas} {seriesHechas === 1 ? 'serie' : 'series'} · <IndicadorGuardado estado={guardado} online={online} />
        </span>
      </header>

      {b.ejercicios.length === 0 && (
        <div className="tarjeta vacio-libre">
          <p>
            <strong>Agrega tu primer ejercicio</strong>
          </p>
          <p className="muted pequeño">
            Si ya lo hiciste antes, verás cuánto peso, reps y RPE hiciste la última vez.
          </p>
        </div>
      )}

      {b.ejercicios.map((ej) => {
        const previo = ultimaPorNombre.get(ej.nombre)
        const total = series(ej.id)
        return (
          <section key={ej.id} className="tarjeta ejercicio">
            <div className="ejercicio-cabecera cabecera-libre">
              <h2>{ej.nombre}</h2>
              <button
                type="button"
                className="btn-icono"
                aria-label={`Quitar ${ej.nombre}`}
                onClick={() => {
                  const tieneDatos = Object.keys(b.valores).some((k) => k.startsWith(`${ej.id}-`))
                  if (!tieneDatos || window.confirm(`¿Quitar ${ej.nombre} y sus series?`)) quitar(ej.id, true)
                }}
              >
                ✕
              </button>
            </div>
            <ResumenUltimaVez ultima={previo} />
            <div className="tabla-series">
              <div className="fila-serie encabezado" aria-hidden>
                <span>#</span>
                <span>Peso kg</span>
                <span>Reps</span>
                <span>RPE</span>
              </div>
              {Array.from({ length: total }, (_, i) => i + 1).map((n) => {
                const v = b.valores[clave(ej.id, n)] ?? VACIO
                const anterior = b.valores[clave(ej.id, n - 1)]
                const ref: SerieAnterior | undefined = previo?.series.find((s) => s.numero_serie === n) ?? previo?.series.at(-1)
                const hecha = v.reps.trim() !== ''
                const rpeMal = !rpeValido(v.rpe)
                return (
                  <div key={n} className={`fila-serie ${hecha ? 'hecha' : ''}`}>
                    <span className="num-serie">{hecha ? '✓' : n}</span>
                    <input
                      inputMode="decimal"
                      aria-label={`${ej.nombre} serie ${n} peso en kg`}
                      placeholder={anterior?.peso || ref?.peso_kg?.toString() || '0'}
                      value={v.peso}
                      onChange={(e) => cambiar(ej.id, n, 'peso', e.target.value)}
                    />
                    <input
                      inputMode="numeric"
                      aria-label={`${ej.nombre} serie ${n} repeticiones`}
                      placeholder={ref?.reps?.toString() ?? '10'}
                      value={v.reps}
                      onChange={(e) => cambiar(ej.id, n, 'reps', e.target.value)}
                    />
                    <input
                      inputMode="decimal"
                      aria-label={`${ej.nombre} serie ${n} RPE (1 a 10)`}
                      aria-invalid={rpeMal}
                      className={rpeMal ? 'invalido' : undefined}
                      placeholder={ref?.rpe?.toString() ?? '-'}
                      value={v.rpe}
                      onChange={(e) => cambiar(ej.id, n, 'rpe', e.target.value)}
                    />
                  </div>
                )
              })}
              {Object.entries(b.valores).some(([k, v]) => k.startsWith(`${ej.id}-`) && !rpeValido(v.rpe)) && (
                <p className="aviso pequeño">El RPE va de 1 a 10 (puedes usar medios: 7.5).</p>
              )}
            </div>
            <div className="fila-acciones acciones-series">
              <button type="button" className="btn btn-sec btn-chico" onClick={() => agregarSerie(ej.id)}>
                + Serie
              </button>
              {total > 1 && (
                <button type="button" className="btn btn-sec btn-chico" onClick={() => quitar(ej.id, false)}>
                  − Serie
                </button>
              )}
            </div>
          </section>
        )
      })}

      <button type="button" className="btn btn-sec btn-agregar" onClick={() => setSelector(true)}>
        + Agregar ejercicio
      </button>
      <p className="ayuda-rpe muted pequeño">
        <strong>RPE</strong>: qué tan duro fue, del 1 al 10. 10 = no podías hacer ni una rep más; 8 = te quedaban 2.
      </p>
      <button
        type="button"
        className="enlace-peligro"
        disabled={descartar.isPending}
        onClick={() => {
          if (window.confirm('¿Descartar este entrenamiento? Se borran las series anotadas y no suma XP.')) {
            descartar.mutate()
          }
        }}
      >
        Descartar entrenamiento
      </button>
      {descartar.isError && <p className="error">{descartar.error.message}</p>}

      <div className="pie-fijo">
        <button className="btn btn-grande btn-brillo" onClick={() => setPanelFin(true)}>
          Terminar sesión 🏁
        </button>
      </div>

      {selector && (
        <SelectorEjercicio
          gruposIniciales={b.grupos}
          yaAgregados={new Set(b.ejercicios.map((e) => e.id))}
          elegir={agregarEjercicio}
          cerrar={() => setSelector(false)}
        />
      )}

      {panelFin && (
        <PanelFinalizar
          sesionId={sesion.id}
          seriesHechas={seriesHechas}
          cerrar={() => setPanelFin(false)}
          antesDeFinalizar={async () => (guardado === 'ok' ? true : guardar())}
          alTerminar={(r) => {
            escribirLS(claveBorradorLibre(sesion.id), null)
            escribirLS(claveInicio(sesion.id), null)
            setPanelFin(false)
            setResultado(r)
          }}
        />
      )}

      {resultado && (
        <Celebracion
          resultado={resultado}
          cerrar={() => {
            setResultado(null)
            void qc.invalidateQueries()
          }}
        />
      )}
    </div>
  )
}

function normalizar(t: string): string {
  return t
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .trim()
}

/** Buscador del catálogo: filtra por grupo muscular y permite crear un ejercicio propio. */
function SelectorEjercicio({
  gruposIniciales,
  yaAgregados,
  elegir,
  cerrar,
}: {
  gruposIniciales: GrupoMuscular[]
  yaAgregados: Set<number>
  elegir: (e: EjercicioCatalogo) => void
  cerrar: () => void
}) {
  const qc = useQueryClient()
  const cat = useQuery({ queryKey: ['catalogo'], queryFn: api.catalogo, staleTime: 60 * 60_000 })
  const [grupo, setGrupo] = useState<GrupoMuscular | 'todos'>(gruposIniciales[0] ?? 'todos')
  const [texto, setTexto] = useState('')

  const crear = useMutation({
    mutationFn: (g: GrupoMuscular) => api.crearEjercicio(texto.trim(), g),
    onSuccess: (e) => {
      void qc.invalidateQueries({ queryKey: ['catalogo'] })
      elegir(e)
    },
  })

  const buscado = normalizar(texto)
  const visibles = (cat.data ?? []).filter(
    (e) => (buscado ? normalizar(e.nombre).includes(buscado) : grupo === 'todos' || e.grupo === grupo),
  )
  const exacto = (cat.data ?? []).some((e) => normalizar(e.nombre) === buscado)
  const porGrupo = GRUPOS.map((g) => ({ ...g, ejercicios: visibles.filter((e) => e.grupo === g.id) })).filter(
    (g) => g.ejercicios.length > 0,
  )

  return (
    <div className="modal-fondo" role="dialog" aria-modal="true" aria-labelledby="titulo-selector" onClick={cerrar}>
      <div className="modal modal-selector" onClick={(e) => e.stopPropagation()}>
        <div className="fila-entre">
          <h2 id="titulo-selector">Agregar ejercicio</h2>
          <button type="button" className="btn-icono" aria-label="Cerrar" onClick={cerrar}>
            ✕
          </button>
        </div>
        <input
          type="search"
          placeholder="Buscar (p. ej. sentadilla)"
          aria-label="Buscar ejercicio"
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
        />
        <div className="chips chips-grupos" role="tablist" aria-label="Grupo muscular">
          <button
            type="button"
            role="tab"
            aria-selected={grupo === 'todos'}
            className={`chip ${grupo === 'todos' ? 'activo' : ''}`}
            onClick={() => setGrupo('todos')}
          >
            Todos
          </button>
          {GRUPOS.map((g) => (
            <button
              key={g.id}
              type="button"
              role="tab"
              aria-selected={grupo === g.id}
              className={`chip ${grupo === g.id ? 'activo' : ''}`}
              onClick={() => setGrupo(g.id)}
            >
              {g.nombre}
            </button>
          ))}
        </div>

        <div className="lista-catalogo">
          {cat.isPending && <p className="muted">Cargando ejercicios…</p>}
          {cat.isError && <p className="error">{cat.error.message}</p>}
          {porGrupo.map((g) => (
            <div key={g.id}>
              {(grupo === 'todos' || buscado) && (
                <p className="sobretitulo">
                  {g.icono} {g.nombre}
                </p>
              )}
              <ul>
                {g.ejercicios.map((e) => (
                  <li key={e.id}>
                    <button
                      type="button"
                      className="item-catalogo"
                      disabled={yaAgregados.has(e.id)}
                      onClick={() => elegir(e)}
                    >
                      <span>{e.nombre}</span>
                      {yaAgregados.has(e.id) ? <span className="muted pequeño">ya está</span> : <span aria-hidden>＋</span>}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {cat.data && porGrupo.length === 0 && !texto.trim() && <p className="muted">No hay ejercicios en este grupo.</p>}
        </div>

        {texto.trim().length >= 2 && !exacto && (
          <div className="crear-ejercicio">
            {grupo === 'todos' ? (
              <p className="muted pequeño">¿No está? Elige arriba su grupo muscular para crear «{texto.trim()}».</p>
            ) : (
              <button type="button" className="btn" disabled={crear.isPending} onClick={() => crear.mutate(grupo)}>
                Crear «{texto.trim()}» en {GRUPOS.find((g) => g.id === grupo)?.nombre.toLowerCase()}
              </button>
            )}
            {crear.isError && <p className="error">{crear.error.message}</p>}
          </div>
        )}
      </div>
    </div>
  )
}
