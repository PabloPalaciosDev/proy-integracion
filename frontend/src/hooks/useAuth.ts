import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { ApiError, api } from '../api/client'
import type { Usuario } from '../api/types'
import { limpiarDatosLocales } from '../almacen'

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await api.me()
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null
        throw e
      }
    },
    staleTime: 5 * 60_000,
  })
}

/**
 * Cambia de usuario en la caché. No usar `qc.clear()`: eliminaría la consulta `['me']`
 * que observa <App>, y el componente no se enteraría del cambio (se quedaría en Login).
 */
function cambiarUsuario(qc: QueryClient, usuario: Usuario | null) {
  qc.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
  qc.setQueryData(['me'], usuario)
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ nombre, password }: { nombre: string; password: string }) =>
      api.login(nombre, password),
    onSuccess: (usuario) => cambiarUsuario(qc, usuario),
  })
}

export function useLogout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.logout(),
    onSettled: async () => {
      await limpiarDatosLocales()
      cambiarUsuario(qc, null)
    },
  })
}
