import { useQuery } from '@tanstack/react-query'
import { useLocation, useParams } from 'react-router'
import { api } from '../api/client'
import { Cargando, ErrorCaja } from '../components/Estados'
import type { EstadoImportado } from '../components/Importador'
import { ProgramaEditor } from '../components/ProgramaEditor'

export default function AdminPrograma() {
  const { id } = useParams()
  const estado = useLocation().state as EstadoImportado | null
  const esNuevo = id === 'nuevo'
  const q = useQuery({
    queryKey: ['programa', id],
    queryFn: () => api.programa(Number(id)),
    enabled: !esNuevo,
  })

  if (esNuevo) {
    return estado?.importado ? (
      <ProgramaEditor key={`importado-${estado.archivo}`} inicial={estado.importado} origen={estado.archivo} />
    ) : (
      <ProgramaEditor key="nuevo" />
    )
  }
  if (q.isPending) return <Cargando />
  if (q.isError) return <ErrorCaja error={q.error} reintentar={q.refetch} />
  return <ProgramaEditor key={q.data.id} programa={q.data} />
}
