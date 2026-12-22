import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { api } from '../api/client'
import type { Hoy as HoyDatos } from '../api/types'
import { CancionDelDia } from '../components/CancionDelDia'
import { Entrenamiento } from '../components/Entrenamiento'
import { EntrenamientoLibre } from '../components/EntrenamientoLibre'
import { BarraProgreso, Cargando, ErrorCaja } from '../components/Estados'
import { InicioLibre } from '../components/InicioLibre'
import { formatFecha } from '../utils'

export default function Hoy() {
  const [params] = useSearchParams()
  const diaParam = params.get('dia')
  const diaId = diaParam ? Number(diaParam) : undefined
  const modoLibre = params.get('modo') === 'libre'
  const q = useQuery({ queryKey: ['hoy', diaId ?? null], queryFn: () => api.hoy(diaId) })

  if (q.isPending) return <Cargando />
  if (q.isError) return <ErrorCaja error={q.error} reintentar={q.refetch} />
  const hoy = q.data

  // Un entrenamiento libre empezado manda: se retoma donde se dejó
  if (hoy.sesion_libre_en_curso) {
    return <EntrenamientoLibre key={hoy.sesion_libre_en_curso.id} sesion={hoy.sesion_libre_en_curso} />
  }

  if (hoy.estado === 'entrenar' && hoy.dia && !modoLibre) {
    return (
      <Entrenamiento
        key={`${hoy.dia.id}-${hoy.sesion_en_curso?.id ?? 'nueva'}`}
        hoy={hoy}
        dia={hoy.dia}
        enlaceLibre={!hoy.sesion_en_curso}
      />
    )
  }

  return <PortadaLibre hoy={hoy} modoLibre={modoLibre} />
}

function PortadaLibre({ hoy, modoLibre }: { hoy: HoyDatos; modoLibre: boolean }) {
  const mensajes: Record<string, { sobre: string; titulo: string; texto: string }> = {
    sin_asignacion: {
      sobre: 'A tu ritmo',
      titulo: 'Entrena a tu aire',
      texto: 'Anota lo que hagas y la próxima vez verás cuánto levantaste.',
    },
    no_iniciado: {
      sobre: 'Tu programa empieza pronto',
      titulo: 'Mientras tanto, entrena libre',
      texto: hoy.inicio_semana ? `El programa arranca el ${formatFecha(hoy.inicio_semana)}.` : '',
    },
    programa_terminado: {
      sobre: '🏆 ¡Programa completado!',
      titulo: 'Sigue sumando',
      texto: `Terminaste "${hoy.programa_nombre}". Mientras llega el siguiente, entrena libre.`,
    },
    semana_completada: {
      sobre: '🎉 ¡Semana completada!',
      titulo: '¿Un extra?',
      texto: 'Hiciste todo lo de esta semana. Si te apetece más, entrena libre.',
    },
  }
  const m = modoLibre
    ? { sobre: hoy.programa_nombre ?? 'Hoy', titulo: 'Entrenamiento libre', texto: 'Cuenta para tu semana igual que un día del programa.' }
    : (mensajes[hoy.estado] ?? mensajes.sin_asignacion)
  const sinPrograma = hoy.estado === 'sin_asignacion'

  return (
    <div className="pagina">
      <header className="cabecera-dia">
        <p className="sobretitulo">{m.sobre}</p>
        <h1 className="titulo-grande">{m.titulo}</h1>
        {m.texto && <p className="muted">{m.texto}</p>}
        {modoLibre && (
          <Link to="/" className="enlace">
            ← Volver al día del programa
          </Link>
        )}
      </header>

      {sinPrograma && hoy.sesiones_programadas > 0 && (
        <div className="tarjeta resumen-semana">
          <div className="fila-entre">
            <strong>
              {Math.min(hoy.sesiones_completadas_semana, hoy.sesiones_programadas)} de {hoy.sesiones_programadas} esta
              semana
            </strong>
            <span className="muted pequeño">
              {hoy.sesiones_completadas_semana >= hoy.sesiones_programadas ? '🔥 ¡Racha asegurada!' : 'para tu racha'}
            </span>
          </div>
          <BarraProgreso
            valor={Math.min(hoy.sesiones_completadas_semana, hoy.sesiones_programadas)}
            max={hoy.sesiones_programadas}
            etiqueta="Sesiones de la semana"
          />
        </div>
      )}

      <InicioLibre />
      <CancionDelDia />

      {hoy.estado === 'semana_completada' && !modoLibre && (
        <Link to="/perfil" className="btn btn-sec">
          Ver mis logros
        </Link>
      )}
    </div>
  )
}
