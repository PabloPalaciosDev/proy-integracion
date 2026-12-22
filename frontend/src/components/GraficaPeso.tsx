import { useState, type PointerEvent } from 'react'
import type { PuntoHistorial } from '../api/types'
import { formatFecha, formatKg } from '../utils'

const W = 340
const H = 200
const M = { top: 16, right: 16, bottom: 28, left: 40 }

function ticksBonitos(min: number, max: number, n = 4): number[] {
  if (min === max) {
    min -= 5
    max += 5
  }
  const crudo = (max - min) / n
  const mag = 10 ** Math.floor(Math.log10(crudo))
  const paso = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((p) => p >= crudo) ?? crudo
  const inicio = Math.floor(min / paso) * paso
  const ticks: number[] = []
  for (let v = inicio; v <= max + paso * 0.5; v += paso) ticks.push(Math.round(v * 100) / 100)
  return ticks
}

/** Línea de peso máximo por sesión de un ejercicio. Una sola serie: sin leyenda, el título la nombra. */
export function GraficaPeso({ puntos }: { puntos: PuntoHistorial[] }) {
  const datos = puntos.filter((p) => p.peso_max !== null) as (PuntoHistorial & { peso_max: number })[]
  const [activo, setActivo] = useState<number | null>(null)

  if (datos.length === 0) return <p className="muted">Aún no hay pesos registrados para este ejercicio.</p>

  const pesos = datos.map((d) => d.peso_max)
  const ticks = ticksBonitos(Math.min(...pesos), Math.max(...pesos))
  const yMin = ticks[0]
  const yMax = ticks[ticks.length - 1]
  const iw = W - M.left - M.right
  const ih = H - M.top - M.bottom
  const x = (i: number) => M.left + (datos.length === 1 ? iw / 2 : (i / (datos.length - 1)) * iw)
  const y = (v: number) => M.top + ih - ((v - yMin) / (yMax - yMin || 1)) * ih
  const path = datos.map((d, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(d.peso_max).toFixed(1)}`).join(' ')

  function mover(e: PointerEvent<SVGRectElement>) {
    const r = e.currentTarget.getBoundingClientRect()
    const px = ((e.clientX - r.left) / r.width) * W
    let mejor = 0
    datos.forEach((_, i) => {
      if (Math.abs(x(i) - px) < Math.abs(x(mejor) - px)) mejor = i
    })
    setActivo(mejor)
  }

  const a = activo !== null ? datos[activo] : null

  return (
    <div className="grafica">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Peso máximo por sesión">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.left} x2={W - M.right} y1={y(t)} y2={y(t)} className="grafica-grid" />
            <text x={M.left - 6} y={y(t)} className="grafica-eje" textAnchor="end" dominantBaseline="middle">
              {t}
            </text>
          </g>
        ))}
        <text x={M.left} y={H - 8} className="grafica-eje" textAnchor="start">
          {formatFecha(datos[0].fecha, false)}
        </text>
        {datos.length > 1 && (
          <text x={W - M.right} y={H - 8} className="grafica-eje" textAnchor="end">
            {formatFecha(datos[datos.length - 1].fecha, false)}
          </text>
        )}
        {a && activo !== null && (
          <line x1={x(activo)} x2={x(activo)} y1={M.top} y2={M.top + ih} className="grafica-cruz" />
        )}
        <path d={path} className="grafica-linea" />
        {datos.map((d, i) => (
          <circle
            key={d.sesion_id}
            cx={x(i)}
            cy={y(d.peso_max)}
            r={activo === i ? 6 : 4}
            className="grafica-punto"
          />
        ))}
        <rect
          x={M.left - 10}
          y={0}
          width={iw + 20}
          height={H}
          fill="transparent"
          onPointerMove={mover}
          onPointerDown={mover}
          onPointerLeave={() => setActivo(null)}
        />
      </svg>
      <div className="grafica-tooltip" aria-live="polite">
        {a ? (
          <>
            <strong>{formatKg(a.peso_max)}</strong> × {a.reps_max_peso ?? '—'} reps
            <span className="muted"> · {formatFecha(a.fecha)}</span>
          </>
        ) : (
          <span className="muted">Toca la gráfica para ver cada sesión</span>
        )}
      </div>
      <details className="grafica-tabla">
        <summary>Ver datos</summary>
        <table>
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Peso máx.</th>
              <th>Reps</th>
              <th>Volumen</th>
            </tr>
          </thead>
          <tbody>
            {datos.map((d) => (
              <tr key={d.sesion_id}>
                <td>{formatFecha(d.fecha, false)}</td>
                <td>{formatKg(d.peso_max)}</td>
                <td>{d.reps_max_peso ?? '—'}</td>
                <td>{d.volumen} kg</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  )
}
