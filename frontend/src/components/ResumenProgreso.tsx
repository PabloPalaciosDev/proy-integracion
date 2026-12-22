import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { formatFecha } from '../utils'
import { BarraProgreso, Cargando, ErrorCaja } from './Estados'

const ICONOS_LOGRO: Record<string, string> = {
  primera_sesion: '👟',
  sesiones_5: '⚡',
  sesiones_10: '💎',
  semana_perfecta: '🌟',
  racha_3: '🔥',
  racha_8: '☄️',
  primer_pr: '🏋️‍♀️',
  xp_1000: '🚀',
  xp_5000: '👑',
}

export function ResumenProgreso({ usuarioId }: { usuarioId?: number }) {
  const progreso = useQuery({ queryKey: ['progreso', usuarioId ?? null], queryFn: () => api.progreso(usuarioId) })
  const logros = useQuery({ queryKey: ['logros', usuarioId ?? null], queryFn: () => api.logros(usuarioId) })

  if (progreso.isPending) return <Cargando />
  if (progreso.isError) return <ErrorCaja error={progreso.error} reintentar={progreso.refetch} />
  const p = progreso.data
  const n = p.nivel
  const desbloqueados = logros.data?.filter((l) => l.desbloqueado).length ?? 0

  return (
    <>
      <section className="tarjeta tarjeta-nivel">
        <div className="nivel-badge" aria-hidden>{n.nivel}</div>
        <div className="nivel-info">
          <p className="sobretitulo">Nivel {n.nivel}</p>
          <h2>{n.nombre}</h2>
          {n.xp_siguiente !== null ? (
            <>
              <BarraProgreso valor={p.xp_total - n.xp_nivel} max={n.xp_siguiente - n.xp_nivel} etiqueta="XP del nivel" />
              <p className="muted pequeño">
                {p.xp_total} XP · faltan {n.xp_siguiente - p.xp_total} para subir
              </p>
            </>
          ) : (
            <p className="muted pequeño">{p.xp_total} XP · ¡nivel máximo!</p>
          )}
        </div>
      </section>

      <div className="stats">
        <div className="stat">
          <span className="stat-valor">🔥 {p.racha_semanas}</span>
          <span className="stat-etiqueta">semanas de racha</span>
        </div>
        <div className="stat">
          <span className="stat-valor">{p.sesiones_completadas}</span>
          <span className="stat-etiqueta">sesiones</span>
        </div>
        <div className="stat">
          <span className="stat-valor">
            {desbloqueados}/{logros.data?.length ?? 0}
          </span>
          <span className="stat-etiqueta">logros</span>
        </div>
      </div>

      <section>
        <h2 className="titulo-seccion">Logros</h2>
        {logros.isError && <p className="error">{logros.error.message}</p>}
        <ul className="grid-logros">
          {logros.data?.map((l) => (
            <li key={l.id} className={`logro ${l.desbloqueado ? 'desbloqueado' : 'bloqueado'}`}>
              <span className="logro-icono" aria-hidden>
                {l.desbloqueado ? (ICONOS_LOGRO[l.codigo] ?? '🏅') : '🔒'}
              </span>
              <strong>{l.nombre}</strong>
              <span className="pequeño">{l.descripcion}</span>
              {l.desbloqueado && l.fecha && <span className="pequeño muted">{formatFecha(l.fecha, false)}</span>}
              <span className="sr-only">{l.desbloqueado ? 'Desbloqueado' : 'Bloqueado'}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
