import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api/client'
import { BarraProgreso, Cargando, ErrorCaja } from '../components/Estados'
import { formatFecha } from '../utils'

export default function Semana() {
  const q = useQuery({ queryKey: ['hoy', null], queryFn: () => api.hoy() })
  if (q.isPending) return <Cargando />
  if (q.isError) return <ErrorCaja error={q.error} reintentar={q.refetch} />
  const h = q.data

  if (h.estado === 'sin_asignacion') return <SemanaLibre />

  if (!h.semana || h.dias_semana.length === 0) {
    return (
      <div className="pagina">
        <h1 className="titulo-grande">Tu semana</h1>
        <p className="muted">
          {h.estado === 'programa_terminado'
            ? '¡Terminaste tu programa! Espera el siguiente reto.'
            : 'Todavía no hay semana activa.'}
        </p>
      </div>
    )
  }

  const hechos = h.dias_semana.filter((d) => d.completado).length
  const total = h.dias_semana.length
  const siguiente = h.dias_semana.find((d) => !d.completado)

  return (
    <div className="pagina">
      <p className="sobretitulo">{h.programa_nombre}</p>
      <h1 className="titulo-grande">
        Semana {h.semana}
        <span className="muted"> / {h.semanas_total}</span>
      </h1>
      {h.inicio_semana && h.fin_semana && (
        <p className="muted">
          {formatFecha(h.inicio_semana)} → {formatFecha(h.fin_semana)}
        </p>
      )}

      <div className="tarjeta resumen-semana">
        <div className="fila-entre">
          <strong>
            {hechos} de {total} días
          </strong>
          <span>{hechos === total ? '🎉 ¡Completa!' : `${total - hechos} pendientes`}</span>
        </div>
        <BarraProgreso valor={hechos} max={total} etiqueta="Días completados" />
      </div>

      <ul className="lista-dias">
        {h.dias_semana.map((d) => (
          <li key={d.id}>
            {d.completado ? (
              <div className="dia-item hecho">
                <span className="dia-check" aria-hidden>✓</span>
                <div>
                  <strong>Día {d.numero_dia}</strong>
                  <span className="muted"> · {d.nombre}</span>
                </div>
                <span className="etiqueta-ok">Hecho</span>
              </div>
            ) : (
              <Link to={`/?dia=${d.id}`} className={`dia-item ${d.id === siguiente?.id ? 'siguiente' : ''}`}>
                <span className="dia-check" aria-hidden>{d.numero_dia}</span>
                <div>
                  <strong>Día {d.numero_dia}</strong>
                  <span className="muted"> · {d.nombre}</span>
                </div>
                <span className="etiqueta-pend">{d.id === siguiente?.id ? 'Siguiente →' : 'Pendiente'}</span>
              </Link>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Sin programa: semana de lunes a domingo; la racha pide unas cuantas sesiones libres. */
function SemanaLibre() {
  const q = useQuery({ queryKey: ['hoy', null], queryFn: () => api.hoy() })
  const h = q.data
  const sesiones = useQuery({
    queryKey: ['sesiones', h?.inicio_semana, h?.fin_semana],
    queryFn: () => api.sesiones({ desde: h?.inicio_semana ?? undefined, hasta: h?.fin_semana ?? undefined }),
    enabled: !!h?.inicio_semana,
  })
  if (!h) return null
  const meta = h.sesiones_programadas
  const hechas = h.sesiones_completadas_semana
  const lista = (sesiones.data ?? []).filter((s) => s.completada)

  return (
    <div className="pagina">
      <p className="sobretitulo">Entrenamiento libre</p>
      <h1 className="titulo-grande">Tu semana</h1>
      {h.inicio_semana && h.fin_semana && (
        <p className="muted">
          {formatFecha(h.inicio_semana)} → {formatFecha(h.fin_semana)}
        </p>
      )}
      <div className="tarjeta resumen-semana">
        <div className="fila-entre">
          <strong>
            {Math.min(hechas, meta)} de {meta} sesiones
          </strong>
          <span>{hechas >= meta ? '🎉 ¡Cumplida!' : `${meta - hechas} para la racha`}</span>
        </div>
        <BarraProgreso valor={Math.min(hechas, meta)} max={meta} etiqueta="Sesiones de la semana" />
      </div>
      <ul className="lista-dias">
        {lista.map((s) => (
          <li key={s.id}>
            <div className="dia-item hecho">
              <span className="dia-check" aria-hidden>
                ✓
              </span>
              <div>
                <strong>{s.dia_nombre}</strong>
                <span className="muted"> · {formatFecha(s.fecha)}</span>
              </div>
              <span className="etiqueta-ok">+{s.xp_ganado} XP</span>
            </div>
          </li>
        ))}
      </ul>
      {hechas < meta && (
        <Link to="/" className="btn btn-brillo">
          Entrenar ahora
        </Link>
      )}
    </div>
  )
}
