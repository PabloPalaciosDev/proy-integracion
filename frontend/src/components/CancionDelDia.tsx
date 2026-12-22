import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

/** Una canción o playlist al día de Karol G, Feid, Rauw Alejandro, Bad Bunny o Taylor Swift. */
export function CancionDelDia({ compacta = false }: { compacta?: boolean }) {
  const q = useQuery({ queryKey: ['musica-hoy'], queryFn: api.cancionDelDia, staleTime: 60 * 60_000 })
  if (!q.data) return null
  const c = q.data
  const que = c.tipo === 'playlist' ? 'Playlist' : 'Canción'

  if (compacta) {
    return (
      <a className="cancion-compacta" href={c.url} target="_blank" rel="noopener noreferrer">
        <span aria-hidden>🎧</span>
        <span>
          <strong>{c.titulo}</strong> · {c.artista}
        </span>
      </a>
    )
  }
  return (
    <section className="tarjeta cancion" aria-label="Música del día">
      <p className="sobretitulo">{que} del día</p>
      <div className="cancion-cuerpo">
        <span className="cancion-disco" aria-hidden>
          🎧
        </span>
        <div>
          <strong className="cancion-titulo">{c.titulo}</strong>
          <span className="muted">{c.artista}</span>
        </div>
      </div>
      <p className="pequeño">{c.mensaje}</p>
      <a className="btn btn-playlist btn-chico" href={c.url} target="_blank" rel="noopener noreferrer">
        Escuchar en Spotify
      </a>
    </section>
  )
}
