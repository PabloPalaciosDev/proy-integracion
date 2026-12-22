import { Metas } from '../components/Metas'
import { ResumenProgreso } from '../components/ResumenProgreso'
import { useLogout, useMe } from '../hooks/useAuth'

export default function Perfil() {
  const { data: usuario } = useMe()
  const logout = useLogout()

  return (
    <div className="pagina">
      <p className="sobretitulo">{usuario?.rol === 'admin' ? 'Administrador' : 'Atleta'}</p>
      <h1 className="titulo-grande">Hola, {usuario?.nombre} 👋</h1>
      {usuario?.rol === 'atleta' && (
        <>
          <ResumenProgreso />
          <Metas />
        </>
      )}
      <button className="btn btn-sec btn-salir" onClick={() => logout.mutate()} disabled={logout.isPending}>
        Cerrar sesión
      </button>
    </div>
  )
}
