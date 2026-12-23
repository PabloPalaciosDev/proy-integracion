import { useState, type FormEvent } from 'react'
import { useLogin } from '../hooks/useAuth'

export default function Login() {
  const [nombre, setNombre] = useState('')
  const [password, setPassword] = useState('')
  const login = useLogin()

  function enviar(e: FormEvent) {
    e.preventDefault()
    login.mutate({ nombre, password })
  }

  return (
    <div className="login">
      <div className="login-logo" aria-hidden>🏋️‍♀️</div>
      <h1 className="titulo-grande">¡Hora de brillar del Pipeline!</h1>
      <p className="muted">Entra para ver tu entrenamiento de hoy.</p>
      <form onSubmit={enviar} className="form tarjeta">
        <label>
          Usuario
          <input
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            required
          />
        </label>
        <label>
          Contraseña
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {login.isError && <p className="error">{login.error.message}</p>}
        <button className="btn btn-grande" disabled={login.isPending}>
          {login.isPending ? 'Entrando…' : 'Entrar 💪'}
        </button>
      </form>
    </div>
  )
}
