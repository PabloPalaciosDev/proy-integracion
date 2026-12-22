import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { Serie, Sesion } from '../api/types'
import { formatFecha, formatKg } from '../utils'
import { Cargando, ErrorCaja } from './Estados'
import { GraficaPeso } from './GraficaPeso'

const CARAS = ['', '😵', '😮‍💨', '🙂', '😎', '🤩']

function agrupar(series: Serie[]): [string, Serie[]][] {
  const m = new Map<string, Serie[]>()
  for (const s of series) {
    const k = s.ejercicio_nombre || 'Ejercicio'
    m.set(k, [...(m.get(k) ?? []), s])
  }
  return [...m.entries()]
}

function TarjetaSesion({ s }: { s: Sesion }) {
  return (
    <details className="tarjeta sesion-item">
      <summary>
        <div>
          <strong>{s.dia_nombre}</strong>
          <span className="muted pequeño">
            {' '}
            · {formatFecha(s.fecha)}
            {s.libre && ' · libre'}
          </span>
        </div>
        <span className="chip">+{s.xp_ganado} XP</span>
      </summary>
      <p className="muted pequeño">
        {s.duracion_min ? `${s.duracion_min} min` : ''} {s.sensacion ? CARAS[s.sensacion] : ''}
      </p>
      {s.notas && <p className="pequeño">“{s.notas}”</p>}
      {agrupar(s.series).map(([nombre, series]) => (
        <div key={nombre} className="sesion-ejercicio">
          <strong className="pequeño">{nombre}</strong>
          <span className="pequeño muted">
            {series
              .map((x) => `${x.peso_kg !== null ? formatKg(x.peso_kg) : '—'} × ${x.reps ?? '—'}${x.rpe !== null ? ` @${x.rpe}` : ''}`)
              .join(' · ')}
          </span>
        </div>
      ))}
    </details>
  )
}

/** Gráfica de peso por ejercicio + lista de sesiones. Reutilizado por la atleta y el admin. */
export function HistorialSesiones({ usuarioId }: { usuarioId?: number }) {
  const sesiones = useQuery({
    queryKey: ['sesiones', usuarioId ?? null],
    queryFn: () => api.sesiones({ usuarioId }),
  })
  const ejercicios = useQuery({
    queryKey: ['ejercicios', usuarioId ?? null],
    queryFn: () => api.ejercicios(usuarioId),
  })
  const [elegido, setElegido] = useState<string | null>(null)
  const ejercicio = elegido ?? ejercicios.data?.[0] ?? null
  const historial = useQuery({
    queryKey: ['historial', ejercicio, usuarioId ?? null],
    queryFn: () => api.historial(ejercicio!, usuarioId),
    enabled: ejercicio !== null,
  })

  if (sesiones.isPending) return <Cargando />
  if (sesiones.isError) return <ErrorCaja error={sesiones.error} reintentar={sesiones.refetch} />

  return (
    <>
      <section className="tarjeta">
        <div className="fila-entre">
          <h2 className="titulo-seccion">Peso por ejercicio</h2>
        </div>
        {ejercicios.data && ejercicios.data.length > 0 ? (
          <>
            <select
              aria-label="Ejercicio"
              value={ejercicio ?? ''}
              onChange={(e) => setElegido(e.target.value)}
            >
              {ejercicios.data.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
            {historial.data && <GraficaPeso puntos={historial.data.puntos} />}
          </>
        ) : (
          <p className="muted">Completa una sesión con pesos para ver tu progreso aquí.</p>
        )}
      </section>

      <h2 className="titulo-seccion">Sesiones ({sesiones.data.length})</h2>
      {sesiones.data.length === 0 && <p className="muted">Aún no hay sesiones terminadas.</p>}
      <div className="lista-sesiones">
        {sesiones.data.map((s) => (
          <TarjetaSesion key={s.id} s={s} />
        ))}
      </div>
    </>
  )
}
