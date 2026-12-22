import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { FinalizarOut } from '../api/types'
import { claveInicio, leerLS } from '../almacen'
import { numeroONull } from '../utils'

export type EstadoGuardado = 'ok' | 'pendiente' | 'guardando' | 'error'

export function IndicadorGuardado({ estado, online }: { estado: EstadoGuardado; online: boolean }) {
  if (!online && estado !== 'ok') return <span className="aviso">guardado en el teléfono</span>
  switch (estado) {
    case 'ok':
      return <span>guardado ✓</span>
    case 'pendiente':
    case 'guardando':
      return <span>guardando…</span>
    case 'error':
      return <span className="aviso">no se pudo guardar, reintentando</span>
  }
}

const SENSACIONES = [
  { v: 1, e: '😵', t: 'Muerta' },
  { v: 2, e: '😮‍💨', t: 'Dura' },
  { v: 3, e: '🙂', t: 'Bien' },
  { v: 4, e: '😎', t: 'Fuerte' },
  { v: 5, e: '🤩', t: 'Brutal' },
]

export function PanelFinalizar({
  sesionId,
  seriesHechas,
  cerrar,
  antesDeFinalizar,
  alTerminar,
}: {
  sesionId: number
  seriesHechas: number
  cerrar: () => void
  antesDeFinalizar: () => Promise<boolean>
  alTerminar: (r: FinalizarOut) => void
}) {
  const [duracion, setDuracion] = useState(() => {
    const inicio = leerLS<number>(claveInicio(sesionId))
    return inicio ? String(Math.min(300, Math.max(1, Math.round((Date.now() - inicio) / 60000)))) : ''
  })
  const [sensacion, setSensacion] = useState<number | null>(null)
  const [notas, setNotas] = useState('')

  const fin = useMutation({
    mutationFn: async () => {
      const ok = await antesDeFinalizar()
      if (!ok) throw new Error('No se pudieron guardar tus series. Revisa la conexión.')
      return api.finalizar(sesionId, {
        duracion_min: numeroONull(duracion),
        sensacion,
        notas: notas.trim() || null,
      })
    },
    onSuccess: alTerminar,
  })

  return (
    <div className="modal-fondo" role="dialog" aria-modal="true" aria-labelledby="titulo-fin">
      <div className="modal">
        <h2 id="titulo-fin">¿Cómo te sentiste?</h2>
        {seriesHechas === 0 && (
          <p className="aviso">No registraste series. Igual sumas XP base, pero ¡anota tus pesos la próxima!</p>
        )}
        <div className="sensaciones" role="radiogroup" aria-label="Sensación">
          {SENSACIONES.map((s) => (
            <button
              key={s.v}
              type="button"
              role="radio"
              aria-checked={sensacion === s.v}
              className={`sensacion ${sensacion === s.v ? 'activa' : ''}`}
              onClick={() => setSensacion(s.v)}
            >
              <span aria-hidden>{s.e}</span>
              <small>{s.t}</small>
            </button>
          ))}
        </div>
        <label>
          Duración (min)
          <input inputMode="numeric" value={duracion} onChange={(e) => setDuracion(e.target.value)} />
        </label>
        <label>
          Notas
          <textarea rows={2} value={notas} onChange={(e) => setNotas(e.target.value)} placeholder="Opcional" />
        </label>
        {fin.isError && <p className="error">{fin.error.message}</p>}
        <div className="fila-acciones">
          <button className="btn btn-sec" onClick={cerrar} disabled={fin.isPending}>
            Seguir entrenando
          </button>
          <button className="btn btn-brillo" onClick={() => fin.mutate()} disabled={fin.isPending}>
            {fin.isPending ? 'Calculando…' : '¡Terminar!'}
          </button>
        </div>
      </div>
    </div>
  )
}
