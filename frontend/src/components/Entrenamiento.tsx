import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import type { Dia, FinalizarOut, Hoy, SerieIn } from '../api/types'
import { claveInicio, escribirLS, leerLS } from '../almacen'
import { useOnline } from '../hooks/useOnline'
import { numeroONull, rangoReps } from '../utils'
import { Celebracion } from './Celebracion'
import { CancionDelDia } from './CancionDelDia'
import { BarraProgreso } from './Estados'
import { IndicadorGuardado, PanelFinalizar, type EstadoGuardado } from './PanelFinalizar'
import { Temporizador } from './Temporizador'
import { ResumenUltimaVez } from './UltimaVez'

interface Valor {
  peso: string
  reps: string
  rir: string
}
type Valores = Record<string, Valor>

const clave = (ejId: number, n: number) => `${ejId}-${n}`
const claveBorrador = (diaId: number) => `gym-borrador-${diaId}`

function valoresIniciales(hoy: Hoy, dia: Dia): Valores {
  const v: Valores = {}
  for (const s of hoy.sesion_en_curso?.series ?? []) {
    if (s.ejercicio_prescrito_id === null) continue
    v[clave(s.ejercicio_prescrito_id, s.numero_serie)] = {
      peso: s.peso_kg?.toString() ?? '',
      reps: s.reps?.toString() ?? '',
      rir: s.rir_real?.toString() ?? '',
    }
  }
  // Un borrador local sin sincronizar tiene prioridad (p. ej. tras perder conexión)
  const borrador = leerLS<Valores>(claveBorrador(dia.id))
  return borrador ? { ...v, ...borrador } : v
}

export function Entrenamiento({ hoy, dia, enlaceLibre = false }: { hoy: Hoy; dia: Dia; enlaceLibre?: boolean }) {
  const qc = useQueryClient()
  const online = useOnline()
  const [sesionId, setSesionId] = useState<number | null>(hoy.sesion_en_curso?.id ?? null)
  const [valores, setValores] = useState<Valores>(() => valoresIniciales(hoy, dia))
  const [tocadas, setTocadas] = useState<Set<string>>(() => new Set(Object.keys(valores)))
  const [version, setVersion] = useState(0)
  const [guardado, setGuardado] = useState<EstadoGuardado>('ok')
  const [panelFin, setPanelFin] = useState(false)
  const [resultado, setResultado] = useState<FinalizarOut | null>(null)
  const versionGuardada = useRef(0)

  // Lo que hizo la última vez en estos ejercicios (por nombre, venga de programa o de sesión libre).
  // Solo cuenta sesiones terminadas, así que la sesión en curso no interfiere.
  const nombres = dia.ejercicios.map((e) => e.nombre)
  const ultima = useQuery({
    queryKey: ['ultima-vez', nombres],
    queryFn: () => api.ultimaVez(nombres),
    staleTime: 5 * 60_000,
  })
  const ultimaPorNombre = new Map((ultima.data ?? []).map((u) => [u.ejercicio, u]))

  const empezar = useMutation({
    mutationFn: () => api.crearSesion(dia.id),
    onSuccess: (s) => {
      setSesionId(s.id)
      if (!leerLS(claveInicio(s.id))) escribirLS(claveInicio(s.id), Date.now())
    },
  })

  const construirSeries = useCallback((): SerieIn[] => {
    return [...tocadas].map((k) => {
      const [ej, n] = k.split('-').map(Number)
      const v = valores[k] ?? { peso: '', reps: '', rir: '' }
      return {
        ejercicio_prescrito_id: ej,
        numero_serie: n,
        peso_kg: numeroONull(v.peso),
        reps: numeroONull(v.reps),
        rir_real: numeroONull(v.rir),
      }
    })
  }, [tocadas, valores])

  const guardar = useCallback(async (): Promise<boolean> => {
    if (sesionId === null) return false
    const v = version
    setGuardado('guardando')
    try {
      await api.guardarSeries(sesionId, construirSeries())
      versionGuardada.current = Math.max(versionGuardada.current, v)
      if (versionGuardada.current >= v) {
        escribirLS(claveBorrador(dia.id), null)
        setGuardado('ok')
      }
      return true
    } catch {
      setGuardado('error')
      return false
    }
  }, [sesionId, version, construirSeries, dia.id])

  // Autoguardado con espera de 800 ms; reintenta al recuperar conexión
  useEffect(() => {
    if (sesionId === null || version === 0 || version <= versionGuardada.current) return
    if (!online) return
    const t = window.setTimeout(() => void guardar(), 800)
    return () => window.clearTimeout(t)
  }, [version, sesionId, online, guardar])

  function cambiar(ejId: number, n: number, campo: keyof Valor, valor: string) {
    const k = clave(ejId, n)
    setValores((prev) => {
      const nuevo = { ...prev, [k]: { ...(prev[k] ?? { peso: '', reps: '', rir: '' }), [campo]: valor } }
      escribirLS(claveBorrador(dia.id), nuevo)
      return nuevo
    })
    setTocadas((prev) => (prev.has(k) ? prev : new Set(prev).add(k)))
    setVersion((x) => x + 1)
    setGuardado('pendiente')
  }

  const seriesTotales = dia.ejercicios.reduce((a, e) => a + e.series, 0)
  const seriesHechas = Object.values(valores).filter((v) => v.reps.trim() !== '').length

  return (
    <div className="pagina">
      <header className="cabecera-dia">
        <p className="sobretitulo">
          {hoy.programa_nombre} · Semana {hoy.semana}/{hoy.semanas_total}
        </p>
        <h1 className="titulo-grande">{dia.nombre}</h1>
        {dia.notas && <p className="muted">{dia.notas}</p>}
        <div className="fila-acciones">
          {dia.url_playlist && (
            <a className="btn btn-playlist" href={dia.url_playlist} target="_blank" rel="noopener noreferrer">
              🎧 Abrir playlist
            </a>
          )}
        </div>
        {!dia.url_playlist && <CancionDelDia compacta />}
        {enlaceLibre && sesionId === null && (
          <Link to="/?modo=libre" className="enlace pequeño">
            ¿Hoy prefieres otra cosa? Entrenamiento libre →
          </Link>
        )}
        {sesionId !== null && (
          <div className="progreso-sesion">
            <BarraProgreso valor={seriesHechas} max={seriesTotales} etiqueta="Series completadas" />
            <span className="muted pequeño">
              {seriesHechas}/{seriesTotales} series · <IndicadorGuardado estado={guardado} online={online} />
            </span>
          </div>
        )}
      </header>

      {dia.ejercicios.map((ej) => (
        <section key={ej.id} className="tarjeta ejercicio">
          <div className="ejercicio-cabecera">
            <h2>{ej.nombre}</h2>
            <div className="chips">
              <span className="chip">
                {ej.series} × {rangoReps(ej.reps_min, ej.reps_max)}
              </span>
              {ej.rir_objetivo !== null && <span className="chip">RIR {ej.rir_objetivo}</span>}
              {ej.descanso_seg ? <Temporizador segundos={ej.descanso_seg} /> : null}
            </div>
          </div>
          {ej.notas && <p className="muted pequeño">{ej.notas}</p>}
          <ResumenUltimaVez ultima={ultimaPorNombre.get(ej.nombre)} />

          {sesionId !== null && (
            <div className="tabla-series">
              <div className="fila-serie encabezado" aria-hidden>
                <span>#</span>
                <span>Peso kg</span>
                <span>Reps</span>
                <span>RIR</span>
              </div>
              {Array.from({ length: ej.series }, (_, i) => i + 1).map((n) => {
                const v = valores[clave(ej.id, n)] ?? { peso: '', reps: '', rir: '' }
                const anterior = valores[clave(ej.id, n - 1)]
                const previa = ultimaPorNombre.get(ej.nombre)?.series.find((x) => x.numero_serie === n)
                const hecha = v.reps.trim() !== ''
                return (
                  <div key={n} className={`fila-serie ${hecha ? 'hecha' : ''}`}>
                    <span className="num-serie">{hecha ? '✓' : n}</span>
                    <input
                      inputMode="decimal"
                      aria-label={`${ej.nombre} serie ${n} peso en kg`}
                      placeholder={anterior?.peso || previa?.peso_kg?.toString() || '0'}
                      value={v.peso}
                      onChange={(e) => cambiar(ej.id, n, 'peso', e.target.value)}
                    />
                    <input
                      inputMode="numeric"
                      aria-label={`${ej.nombre} serie ${n} repeticiones`}
                      placeholder={previa?.reps?.toString() ?? rangoReps(ej.reps_min, ej.reps_max)}
                      value={v.reps}
                      onChange={(e) => cambiar(ej.id, n, 'reps', e.target.value)}
                    />
                    <input
                      inputMode="numeric"
                      aria-label={`${ej.nombre} serie ${n} RIR`}
                      placeholder={ej.rir_objetivo?.toString() ?? '-'}
                      value={v.rir}
                      onChange={(e) => cambiar(ej.id, n, 'rir', e.target.value)}
                    />
                  </div>
                )
              })}
            </div>
          )}
        </section>
      ))}

      <div className="pie-fijo">
        {sesionId === null ? (
          <button
            className="btn btn-grande btn-brillo"
            onClick={() => empezar.mutate()}
            disabled={empezar.isPending || !online}
          >
            {empezar.isPending ? 'Preparando…' : online ? '¡Empezar entrenamiento! 🚀' : 'Necesitas conexión para empezar'}
          </button>
        ) : (
          <button className="btn btn-grande btn-brillo" onClick={() => setPanelFin(true)}>
            Terminar sesión 🏁
          </button>
        )}
        {empezar.isError && <p className="error">{empezar.error.message}</p>}
      </div>

      {panelFin && sesionId !== null && (
        <PanelFinalizar
          sesionId={sesionId}
          seriesHechas={seriesHechas}
          cerrar={() => setPanelFin(false)}
          antesDeFinalizar={async () => (guardado === 'ok' ? true : guardar())}
          alTerminar={(r) => {
            escribirLS(claveBorrador(dia.id), null)
            escribirLS(claveInicio(sesionId), null)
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
