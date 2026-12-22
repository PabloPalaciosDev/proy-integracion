import { Navigate, Route, Routes } from 'react-router'
import { Layout } from './components/Layout'
import { useMe } from './hooks/useAuth'
import Admin from './pages/Admin'
import AdminAtleta from './pages/AdminAtleta'
import AdminPrograma from './pages/AdminPrograma'
import Historial from './pages/Historial'
import Hoy from './pages/Hoy'
import Login from './pages/Login'
import Perfil from './pages/Perfil'
import Salud from './pages/Salud'
import Semana from './pages/Semana'

export default function App() {
  const { data: usuario, isPending, isError, refetch } = useMe()

  if (isPending) return <div className="pantalla-centro"><div className="spinner" /></div>
  if (isError)
    return (
      <div className="pantalla-centro">
        <p>No pudimos conectar con el servidor.</p>
        <button className="btn" onClick={() => refetch()}>Reintentar</button>
      </div>
    )
  if (!usuario) return <Login />

  if (usuario.rol === 'admin') {
    return (
      <Routes>
        <Route element={<Layout rol="admin" />}>
          <Route path="/admin" element={<Admin />} />
          <Route path="/admin/programa/:id" element={<AdminPrograma />} />
          <Route path="/admin/atleta" element={<AdminAtleta />} />
          <Route path="/perfil" element={<Perfil />} />
          <Route path="*" element={<Navigate to="/admin" replace />} />
        </Route>
      </Routes>
    )
  }

  return (
    <Routes>
      <Route element={<Layout rol="atleta" />}>
        <Route path="/" element={<Hoy />} />
        <Route path="/semana" element={<Semana />} />
        <Route path="/perfil" element={<Perfil />} />
        <Route path="/historial" element={<Historial />} />
        <Route path="/salud" element={<Salud />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
