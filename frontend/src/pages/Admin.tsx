import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api/client'
import { Cargando, ErrorCaja } from '../components/Estados'
import { Importador } from '../components/Importador'

export default function Admin() {
  const qc = useQueryClient()
  const programas = useQuery({ queryKey: ['programas'], queryFn: api.programas })
  const asignaciones = useQuery({ queryKey: ['asignaciones'], queryFn: api.asignaciones })
  const borrar = useMutation({
    mutationFn: (id: number) => api.borrarPrograma(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['programas'] }),
  })

  if (programas.isPending) return <Cargando />
  if (programas.isError) return <ErrorCaja error={programas.error} reintentar={programas.refetch} />
  const activos = new Set(asignaciones.data?.filter((a) => a.activo).map((a) => a.programa_id))

  return (
    <div className="pagina">
      <div className="fila-entre">
        <h1 className="titulo-grande">Programas</h1>
        <Link to="/admin/programa/nuevo" className="btn btn-chico">
          + Nuevo
        </Link>
      </div>
      <Importador />
      {programas.data.length === 0 && (
        <p className="muted">Crea el primer programa y asígnalo desde la pestaña Atleta.</p>
      )}
      {borrar.isError && <p className="error">{borrar.error.message}</p>}
      <ul className="lista-programas">
        {programas.data.map((p) => (
          <li key={p.id} className="tarjeta programa-item">
            <div>
              <strong>{p.nombre}</strong>
              {activos.has(p.id) && <span className="etiqueta-ok"> Activo</span>}
              <p className="muted pequeño">
                {p.semanas_total} semanas · {p.num_dias} días en total
              </p>
            </div>
            <div className="fila-acciones">
              <Link to={`/admin/programa/${p.id}`} className="btn btn-sec btn-chico">
                Editar
              </Link>
              <button
                className="btn btn-peligro btn-chico"
                disabled={borrar.isPending}
                onClick={() => {
                  if (window.confirm(`¿Borrar "${p.nombre}"? Esta acción no se puede deshacer.`)) borrar.mutate(p.id)
                }}
              >
                Borrar
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
