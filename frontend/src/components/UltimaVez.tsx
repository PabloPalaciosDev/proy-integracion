import type { SerieAnterior, UltimaVez } from '../api/types'
import { formatFecha } from '../utils'

function textoSerie(s: SerieAnterior): string {
  const partes: string[] = []
  if (s.peso_kg !== null) partes.push(`${s.peso_kg} kg`)
  if (s.reps !== null) partes.push(`× ${s.reps}`)
  if (s.rpe !== null) partes.push(`@${s.rpe}`)
  else if (s.rir_real !== null) partes.push(`RIR ${s.rir_real}`)
  return partes.join(' ') || '—'
}

/** "La última vez: 40 kg × 10 @8 · 42,5 kg × 8 @9" para saber qué peso poner hoy. */
export function ResumenUltimaVez({ ultima }: { ultima: UltimaVez | undefined }) {
  if (!ultima) return null
  return (
    <div className="ultima-vez">
      <span className="ultima-vez-titulo">
        La última vez <span className="muted">· {formatFecha(ultima.fecha)}</span>
      </span>
      <ol className="ultima-vez-series">
        {ultima.series.map((s) => (
          <li key={s.numero_serie}>{textoSerie(s)}</li>
        ))}
      </ol>
    </div>
  )
}
