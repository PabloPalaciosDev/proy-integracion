import type { FinalizarOut } from '../api/types'
import { BarraProgreso } from './Estados'

const COLORES = ['#ff3d9a', '#ff8cc6', '#ffd1e8', '#d81b7a', '#7cf5c4']
// Confeti determinista (sin Math.random en render)
const CONFETI = Array.from({ length: 36 }, (_, i) => ({
  left: (i * 37) % 100,
  delay: ((i * 13) % 10) / 10,
  dur: 2.2 + ((i * 7) % 10) / 10,
  color: COLORES[i % COLORES.length],
  rot: (i * 47) % 360,
}))

export function Celebracion({ resultado, cerrar }: { resultado: FinalizarOut; cerrar: () => void }) {
  const { desglose, progreso, logros_desbloqueados: logros } = resultado
  const nivel = progreso.nivel
  const lineas = [
    { t: 'Sesión completada', v: desglose.base },
    { t: 'Series registradas', v: desglose.por_series },
    { t: resultado.sesion.libre ? 'Sesión completa (3 × 3)' : 'Todas las series', v: desglose.bonus_todas_series },
    { t: 'Peso en todas', v: desglose.bonus_peso },
  ].filter((l) => l.v > 0)

  return (
    <div className="modal-fondo celebracion" role="dialog" aria-modal="true" aria-labelledby="titulo-xp">
      <div className="confeti" aria-hidden>
        {CONFETI.map((c, i) => (
          <i
            key={i}
            style={{
              left: `${c.left}%`,
              background: c.color,
              animationDelay: `${c.delay}s`,
              animationDuration: `${c.dur}s`,
              transform: `rotate(${c.rot}deg)`,
            }}
          />
        ))}
      </div>
      <div className="modal modal-celebracion">
        <p className="sobretitulo">¡Sesión terminada!</p>
        <h2 id="titulo-xp" className="xp-gigante">+{resultado.xp_ganado} XP</h2>
        <p className="mensaje-motivador">{resultado.mensaje}</p>

        <ul className="desglose">
          {lineas.map((l) => (
            <li key={l.t}>
              <span>{l.t}</span>
              <strong>+{l.v}</strong>
            </li>
          ))}
        </ul>

        {logros.length > 0 && (
          <div className="logros-nuevos">
            <h3>🏅 ¡Logro desbloqueado!</h3>
            {logros.map((l) => (
              <div key={l.id} className="logro-nuevo">
                <strong>{l.nombre}</strong>
                <span className="muted pequeño">{l.descripcion}</span>
              </div>
            ))}
          </div>
        )}

        <div className="nivel-mini">
          <div className="fila-entre">
            <span>
              Nivel {nivel.nivel} · <strong>{nivel.nombre}</strong>
            </span>
            <span className="muted pequeño">{progreso.xp_total} XP</span>
          </div>
          {nivel.xp_siguiente !== null && (
            <BarraProgreso
              valor={progreso.xp_total - nivel.xp_nivel}
              max={nivel.xp_siguiente - nivel.xp_nivel}
              etiqueta="Progreso de nivel"
            />
          )}
          {progreso.racha_semanas > 0 && (
            <p className="pequeño">🔥 Racha: {progreso.racha_semanas} {progreso.racha_semanas === 1 ? 'semana' : 'semanas'}</p>
          )}
        </div>

        <button className="btn btn-grande btn-brillo" onClick={cerrar} autoFocus>
          ¡Vamos! 💪
        </button>
      </div>
    </div>
  )
}
