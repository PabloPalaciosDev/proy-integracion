import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { GrupoMuscular } from '../api/types'
import { GRUPOS } from '../api/types'
import { claveBorradorLibre, escribirLS } from '../almacen'
import { useOnline } from '../hooks/useOnline'

/** Elegir qué se entrena hoy (pierna, glúteo…) y empezar una sesión libre. */
export function InicioLibre() {
  const qc = useQueryClient()
  const online = useOnline()
  const [grupos, setGrupos] = useState<GrupoMuscular[]>([])

  const empezar = useMutation({
    mutationFn: () => api.crearSesionLibre(grupos),
    onSuccess: async (s) => {
      // Si ya había una en curso, se retoma tal cual; si es nueva, se guardan los grupos para el buscador
      if (s.series.length === 0) {
        escribirLS(claveBorradorLibre(s.id), { ejercicios: [], valores: {}, numSeries: {}, grupos })
      }
      await qc.invalidateQueries({ queryKey: ['hoy'] })
    },
  })

  function alternar(g: GrupoMuscular) {
    setGrupos((prev) => (prev.includes(g) ? prev.filter((x) => x !== g) : [...prev, g]))
  }

  return (
    <section className="tarjeta inicio-libre" aria-labelledby="titulo-libre">
      <h2 id="titulo-libre">¿Qué entrenas hoy?</h2>
      <p className="muted pequeño">Elige uno o varios grupos y anota lo que vayas haciendo.</p>
      <div className="grupos-grid" role="group" aria-label="Grupos musculares">
        {GRUPOS.map((g) => {
          const activo = grupos.includes(g.id)
          return (
            <button
              key={g.id}
              type="button"
              aria-pressed={activo}
              className={`grupo-btn ${activo ? 'activo' : ''}`}
              onClick={() => alternar(g.id)}
            >
              <span aria-hidden>{g.icono}</span>
              {g.nombre}
            </button>
          )
        })}
      </div>
      <button
        type="button"
        className="btn btn-grande btn-brillo"
        disabled={empezar.isPending || !online}
        onClick={() => empezar.mutate()}
      >
        {empezar.isPending
          ? 'Preparando…'
          : !online
            ? 'Necesitas conexión para empezar'
            : grupos.length === 0
              ? 'Empezar entrenamiento libre 🚀'
              : '¡Vamos! 🚀'}
      </button>
      {empezar.isError && <p className="error">{empezar.error.message}</p>}
    </section>
  )
}
