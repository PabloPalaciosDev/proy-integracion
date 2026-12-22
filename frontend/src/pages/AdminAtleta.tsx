import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { Cargando, ErrorCaja } from '../components/Estados'
import { HistorialSesiones } from '../components/HistorialSesiones'
import { Metas } from '../components/Metas'
import { Salud } from '../components/Salud'
import { ResumenProgreso } from '../components/ResumenProgreso'
import { formatFecha, hoyISO } from '../utils'

export default function AdminAtleta() {
  const atletas = useQuery({ queryKey: ['atletas'], queryFn: api.atletas })
  const [elegida, setElegida] = useState<number | null>(null)

  if (atletas.isPending) return <Cargando />
  if (atletas.isError) return <ErrorCaja error={atletas.error} reintentar={atletas.refetch} />
  if (atletas.data.length === 0) {
    return (
      <div className="pagina">
        <h1 className="titulo-grande">Atleta</h1>
        <p className="muted">
          No hay atletas. Créala con <code>uv run python -m app.cli crear-usuario --rol atleta</code>.
        </p>
      </div>
    )
  }
  const usuarioId = elegida ?? atletas.data[0].id
  const nombre = atletas.data.find((a) => a.id === usuarioId)?.nombre

  return (
    <div className="pagina">
      <h1 className="titulo-grande">{nombre}</h1>
      {atletas.data.length > 1 && (
        <select aria-label="Atleta" value={usuarioId} onChange={(e) => setElegida(Number(e.target.value))}>
          {atletas.data.map((a) => (
            <option key={a.id} value={a.id}>
              {a.nombre}
            </option>
          ))}
        </select>
      )}
      <Asignar usuarioId={usuarioId} />
      <ResumenProgreso usuarioId={usuarioId} />
      <Metas usuarioId={usuarioId} />
      <h2 className="titulo-seccion">Salud (solo lectura)</h2>
      <Salud usuarioId={usuarioId} />
      <HistorialSesiones usuarioId={usuarioId} />
    </div>
  )
}

function Asignar({ usuarioId }: { usuarioId: number }) {
  const qc = useQueryClient()
  const programas = useQuery({ queryKey: ['programas'], queryFn: api.programas })
  const asignaciones = useQuery({ queryKey: ['asignaciones'], queryFn: api.asignaciones })
  const hoy = useQuery({ queryKey: ['hoy-admin', usuarioId], queryFn: () => api.hoy(undefined, usuarioId) })
  const [programaId, setProgramaId] = useState<number | ''>('')
  const [fecha, setFecha] = useState(hoyISO())

  const asignar = useMutation({
    mutationFn: () => api.asignar(Number(programaId), usuarioId, fecha),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['asignaciones'] })
      void qc.invalidateQueries({ queryKey: ['hoy-admin'] })
    },
  })

  const activa = asignaciones.data?.find((a) => a.usuario_id === usuarioId && a.activo)
  const progActivo = programas.data?.find((p) => p.id === activa?.programa_id)

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (activa && !window.confirm('Esto reemplaza el programa activo actual. ¿Continuar?')) return
    asignar.mutate()
  }

  return (
    <section className="tarjeta form">
      <h2 className="titulo-seccion">Programa asignado</h2>
      {activa && progActivo ? (
        <p>
          <strong>{progActivo.nombre}</strong>
          <span className="muted"> · desde {formatFecha(activa.fecha_inicio)}</span>
          {hoy.data?.semana && (
            <span className="muted">
              {' '}
              · semana {hoy.data.semana}, {hoy.data.sesiones_completadas_semana}/{hoy.data.sesiones_programadas}{' '}
              sesiones
            </span>
          )}
        </p>
      ) : (
        <p className="muted">Sin programa activo.</p>
      )}
      <form onSubmit={enviar} className="form">
        <div className="fila-2">
          <label>
            Programa
            <select
              value={programaId}
              onChange={(e) => setProgramaId(e.target.value ? Number(e.target.value) : '')}
              required
            >
              <option value="">Elegir…</option>
              {programas.data?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre}
                </option>
              ))}
            </select>
          </label>
          <label>
            Inicio
            <input type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} required />
          </label>
        </div>
        {asignar.isError && <p className="error">{asignar.error.message}</p>}
        {asignar.isSuccess && <p className="ok">¡Programa asignado!</p>}
        <button className="btn" disabled={asignar.isPending || programaId === ''}>
          Asignar programa
        </button>
      </form>
    </section>
  )
}
