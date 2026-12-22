import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import type { TipoMeta } from '../api/types'
import { formatFecha, numeroONull } from '../utils'
import { BarraProgreso } from './Estados'

export function Metas({ usuarioId }: { usuarioId?: number }) {
  const qc = useQueryClient()
  const metas = useQuery({ queryKey: ['metas', usuarioId ?? null], queryFn: () => api.metas(usuarioId) })
  const [abierto, setAbierto] = useState(false)

  return (
    <section>
      <div className="fila-entre">
        <h2 className="titulo-seccion">Metas</h2>
        <button className="btn btn-sec btn-chico" onClick={() => setAbierto((v) => !v)}>
          {abierto ? 'Cancelar' : '+ Nueva meta'}
        </button>
      </div>
      {abierto && (
        <FormMeta
          usuarioId={usuarioId}
          alGuardar={() => {
            setAbierto(false)
            void qc.invalidateQueries({ queryKey: ['metas'] })
          }}
        />
      )}
      {metas.isError && <p className="error">{metas.error.message}</p>}
      {metas.data?.length === 0 && !abierto && (
        <p className="muted">Sin metas todavía. ¡Ponte un reto!</p>
      )}
      <ul className="lista-metas">
        {metas.data?.map((m) => (
          <li key={m.id} className={`tarjeta meta ${m.cumplida ? 'cumplida' : ''}`}>
            <div className="fila-entre">
              <strong>
                {m.cumplida ? '✅ ' : '🎯 '}
                {m.descripcion}
              </strong>
              <span className="pequeño">
                {m.valor_actual}/{m.valor_objetivo} {m.tipo === 'peso_ejercicio' ? 'kg' : 'ses.'}
              </span>
            </div>
            <BarraProgreso valor={m.valor_actual} max={m.valor_objetivo} etiqueta={m.descripcion} />
            <span className="muted pequeño">
              {m.tipo === 'peso_ejercicio' ? `Peso máximo en ${m.ejercicio}` : 'Sesiones totales'}
              {m.fecha_limite && ` · hasta el ${formatFecha(m.fecha_limite, false)}`}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

function FormMeta({ usuarioId, alGuardar }: { usuarioId?: number; alGuardar: () => void }) {
  const [descripcion, setDescripcion] = useState('')
  const [tipo, setTipo] = useState<TipoMeta>('sesiones_totales')
  const [ejercicio, setEjercicio] = useState('')
  const [objetivo, setObjetivo] = useState('')
  const [fecha, setFecha] = useState('')
  const ejercicios = useQuery({ queryKey: ['ejercicios', usuarioId ?? null], queryFn: () => api.ejercicios(usuarioId) })

  const crear = useMutation({
    mutationFn: () =>
      api.crearMeta({
        descripcion: descripcion.trim(),
        tipo,
        ejercicio: tipo === 'peso_ejercicio' ? ejercicio.trim() : null,
        valor_objetivo: numeroONull(objetivo) ?? 0,
        fecha_limite: fecha || null,
        usuario_id: usuarioId,
      }),
    onSuccess: alGuardar,
  })

  function enviar(e: FormEvent) {
    e.preventDefault()
    crear.mutate()
  }

  return (
    <form className="tarjeta form" onSubmit={enviar}>
      <label>
        Descripción
        <input
          value={descripcion}
          onChange={(e) => setDescripcion(e.target.value)}
          placeholder="Ej.: Sentadilla con 60 kg"
          required
        />
      </label>
      <label>
        Tipo
        <select value={tipo} onChange={(e) => setTipo(e.target.value as TipoMeta)}>
          <option value="sesiones_totales">Sesiones totales</option>
          <option value="peso_ejercicio">Peso en un ejercicio</option>
        </select>
      </label>
      {tipo === 'peso_ejercicio' && (
        <label>
          Ejercicio
          <input
            list="lista-ejercicios"
            value={ejercicio}
            onChange={(e) => setEjercicio(e.target.value)}
            placeholder="Ej.: Sentadilla"
            required
          />
          <datalist id="lista-ejercicios">
            {ejercicios.data?.map((n) => <option key={n} value={n} />)}
          </datalist>
        </label>
      )}
      <div className="fila-2">
        <label>
          Objetivo {tipo === 'peso_ejercicio' ? '(kg)' : '(sesiones)'}
          <input inputMode="decimal" value={objetivo} onChange={(e) => setObjetivo(e.target.value)} required />
        </label>
        <label>
          Fecha límite
          <input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} />
        </label>
      </div>
      {crear.isError && <p className="error">{crear.error.message}</p>}
      <button className="btn" disabled={crear.isPending}>
        Guardar meta
      </button>
    </form>
  )
}
