import { NavLink, Outlet } from 'react-router'
import type { Rol } from '../api/types'
import { useOnline } from '../hooks/useOnline'

const NAV_ATLETA = [
  { to: '/', label: 'Hoy', icono: '🔥', end: true },
  { to: '/semana', label: 'Semana', icono: '📅', end: false },
  { to: '/historial', label: 'Historial', icono: '📈', end: false },
  { to: '/salud', label: 'Salud', icono: '💗', end: false },
  { to: '/perfil', label: 'Perfil', icono: '👑', end: false },
]

const NAV_ADMIN = [
  { to: '/admin', label: 'Programas', icono: '📋', end: true },
  { to: '/admin/atleta', label: 'Atleta', icono: '🏋️', end: false },
  { to: '/perfil', label: 'Cuenta', icono: '⚙️', end: false },
]

export function Layout({ rol }: { rol: Rol }) {
  const online = useOnline()
  const nav = rol === 'admin' ? NAV_ADMIN : NAV_ATLETA
  return (
    <div className="app">
      {!online && <div className="banner-offline">Sin conexión · mostrando lo último guardado</div>}
      <main className="contenido">
        <Outlet />
      </main>
      <nav className="tabbar" aria-label="Navegación principal">
        {nav.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} className="tab">
            <span className="tab-icono" aria-hidden>{n.icono}</span>
            <span>{n.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
