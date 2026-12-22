import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import type { PerfilSalud, RegistroSaludIn } from '../api/types'
import { formatFecha, hoyISO } from '../utils'
import { Cargando, ErrorCaja } from './Estados'

const TENDENCIA = { sube: '↗ subiendo', baja: '↘ bajando', estable: '→ estable' } as const

function numeroONull(v: string): number | null {
  const n = Number(v.replace(',', '.'))
  return v.trim() === '' || Number.isNaN(n) ? null : n
}

/** Salud y bienestar. Con `usuarioId` (admin) es solo lectura. */
export function Salud({ usuarioId }: { usuarioId?: number }) {
  const soloLectura = usuarioId !== undefined
  const clave = usuarioId ?? null
  const resumen = useQuery({ queryKey: ['salud-resumen', clave], queryFn: () => api.resumenSalud(usuarioId) })
  const registros = useQuery({ queryKey: ['salud-registros', clave], queryFn: () => api.registrosSalud(usuarioId) })

  if (resumen.isPending || registros.isPending) return <Cargando />
  if (resumen.isError) return <ErrorCaja error={resumen.error} reintentar={resumen.refetch} />
  if (registros.isError) return <ErrorCaja error={registros.error} reintentar={registros.refetch} />
  const r = resumen.data

  return (
    <section className="salud" aria-label="Salud y bienestar">
      <p className="aviso-salud muted">Información de bienestar, no sustituye consejo médico.</p>
      {r.aviso && (
        <p className="tarjeta aviso-descanso" role="status">
          {r.aviso}
        </p>
      )}
      <div className="rejilla-stats">
        <Dato etiqueta="Peso" valor={r.peso_actual !== null ? `${r.peso_actual} kg` : '—'} nota={r.tendencia_peso ? TENDENCIA[r.tendencia_peso] : undefined} />
        <Dato etiqueta="IMC" valor={r.imc !== null ? String(r.imc) : '—'} nota={r.categoria_imc ?? 'Falta altura o peso'} />
        <Dato etiqueta="Sueño (7 d)" valor={r.sueno_promedio_7d !== null ? `${r.sueno_promedio_7d} h` : '—'} />
        <Dato etiqueta="Agua (7 d)" valor={r.agua_promedio_7d !== null ? `${Math.round(r.agua_promedio_7d)} ml` : '—'} />
        <Dato etiqueta="FC reposo" valor={r.fc_reposo_promedio_7d !== null ? `${Math.round(r.fc_reposo_promedio_7d)} lpm` : '—'} />
      </div>
      {!soloLectura && <FormRegistro />}
      <Lista registros={registros.data} soloLectura={soloLectura} />
      <Perfil usuarioId={usuarioId} soloLectura={soloLectura} />
    </section>
  )
}

function Dato({ etiqueta, valor, nota }: { etiqueta: string; valor: string; nota?: string }) {
  return (
    <div className="tarjeta dato-salud">
      <span className="muted">{etiqueta}</span>
      <strong>{valor}</strong>
      {nota && <span className="muted">{nota}</span>}
    </div>
  )
}

function FormRegistro() {
  const qc = useQueryClient()
  const [abierto, setAbierto] = useState(false)
  const [f, setF] = useState({
    peso: '', cintura: '', fc: '', sueno: '', agua: '', energia: '', dolor: '', notas: '',
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  const guardar = useMutation({
    mutationFn: () => {
      const datos: RegistroSaludIn = {
        fecha: hoyISO(),
        peso_kg: numeroONull(f.peso),
        cintura_cm: numeroONull(f.cintura),
        fc_reposo: numeroONull(f.fc),
        horas_sueno: numeroONull(f.sueno),
        agua_ml: numeroONull(f.agua),
        energia: numeroONull(f.energia),
        dolor: numeroONull(f.dolor),
        notas: f.notas.trim() || null,
      }
      return api.guardarRegistroSalud(datos)
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['salud-resumen'] })
      void qc.invalidateQueries({ queryKey: ['salud-registros'] })
      setAbierto(false)
    },
  })

  function enviar(e: FormEvent) {
    e.preventDefault()
    guardar.mutate()
  }

  if (!abierto)
    return (
      <button className="btn" onClick={() => setAbierto(true)}>
        Registrar cómo estoy hoy
      </button>
    )

  return (
    <form className="tarjeta form" onSubmit={enviar}>
      <div className="fila-2">
        <label>Peso (kg)<input inputMode="decimal" value={f.peso} onChange={set('peso')} /></label>
        <label>Cintura (cm)<input inputMode="decimal" value={f.cintura} onChange={set('cintura')} /></label>
      </div>
      <div className="fila-2">
        <label>FC en reposo<input inputMode="numeric" value={f.fc} onChange={set('fc')} /></label>
        <label>Sueño (horas)<input inputMode="decimal" value={f.sueno} onChange={set('sueno')} /></label>
      </div>
      <div className="fila-2">
        <label>Agua (ml)<input inputMode="numeric" value={f.agua} onChange={set('agua')} /></label>
        <label>
          Energía (1-5)
          <select value={f.energia} onChange={set('energia')}>
            <option value="">—</option>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
      </div>
      <label>
        Dolor (0-10)
        <select value={f.dolor} onChange={set('dolor')}>
          <option value="">—</option>
          {Array.from({ length: 11 }, (_, n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <label>
        Notas (se guardan cifradas)
        <textarea rows={2} maxLength={1000} value={f.notas} onChange={set('notas')} />
      </label>
      {guardar.isError && <p className="error">{guardar.error.message}</p>}
      <div className="fila-acciones">
        <button type="button" className="btn btn-sec" onClick={() => setAbierto(false)}>Cancelar</button>
        <button className="btn" disabled={guardar.isPending}>Guardar</button>
      </div>
    </form>
  )
}

function Lista({ registros, soloLectura }: { registros: import('../api/types').RegistroSalud[]; soloLectura: boolean }) {
  const qc = useQueryClient()
  const borrar = useMutation({
    mutationFn: (id: number) => api.borrarRegistroSalud(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['salud-resumen'] })
      void qc.invalidateQueries({ queryKey: ['salud-registros'] })
    },
  })
  if (registros.length === 0) return <p className="muted">Aún no hay registros de salud.</p>
  return (
    <div className="lista-salud">
      <h2 className="titulo-seccion">Últimos registros</h2>
      {registros.slice(0, 14).map((x) => (
        <div key={x.id} className="tarjeta fila-entre">
          <div>
            <strong>{formatFecha(x.fecha)}</strong>
            <p className="muted">
              {[
                x.peso_kg !== null && `${x.peso_kg} kg`,
                x.horas_sueno !== null && `${x.horas_sueno} h sueño`,
                x.agua_ml !== null && `${x.agua_ml} ml agua`,
                x.energia !== null && `energía ${x.energia}/5`,
                x.dolor !== null && `dolor ${x.dolor}/10`,
              ].filter(Boolean).join(' · ') || 'Sin datos'}
            </p>
            {x.notas && <p>{x.notas}</p>}
          </div>
          {!soloLectura && (
            <button className="btn btn-sec" aria-label={`Borrar registro del ${x.fecha}`} onClick={() => borrar.mutate(x.id)}>
              🗑
            </button>
          )}
        </div>
      ))}
    </div>
  )
}

function Perfil({ usuarioId, soloLectura }: { usuarioId?: number; soloLectura: boolean }) {
  const qc = useQueryClient()
  const perfil = useQuery({ queryKey: ['salud-perfil', usuarioId ?? null], queryFn: () => api.perfilSalud(usuarioId) })
  const [edicion, setEdicion] = useState<Record<string, string> | null>(null)

  const guardar = useMutation({
    mutationFn: (p: PerfilSalud) => api.guardarPerfilSalud(p),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['salud-perfil'] })
      void qc.invalidateQueries({ queryKey: ['salud-resumen'] })
      setEdicion(null)
    },
  })

  if (perfil.isPending) return <Cargando />
  if (perfil.isError) return <ErrorCaja error={perfil.error} reintentar={perfil.refetch} />
  const p = perfil.data
  const campos: [keyof PerfilSalud, string][] = [
    ['objetivo', 'Objetivo'],
    ['lesiones', 'Lesiones'],
    ['alergias', 'Alergias'],
    ['condiciones', 'Condiciones médicas'],
  ]

  if (edicion === null)
    return (
      <div className="tarjeta">
        <h2 className="titulo-seccion">Perfil de salud</h2>
        <p>Altura: {p.altura_cm !== null ? `${p.altura_cm} cm` : '—'}</p>
        {campos.map(([k, etiqueta]) => (
          <p key={k}>{etiqueta}: {(p[k] as string | null) || '—'}</p>
        ))}
        {!soloLectura && (
          <button
            className="btn btn-sec"
            onClick={() =>
              setEdicion({
                altura: p.altura_cm?.toString() ?? '',
                objetivo: p.objetivo ?? '',
                lesiones: p.lesiones ?? '',
                alergias: p.alergias ?? '',
                condiciones: p.condiciones ?? '',
              })
            }
          >
            Editar perfil
          </button>
        )}
      </div>
    )

  const set = (k: string) => (e: { target: { value: string } }) => setEdicion({ ...edicion, [k]: e.target.value })
  return (
    <form
      className="tarjeta form"
      onSubmit={(e) => {
        e.preventDefault()
        guardar.mutate({
          altura_cm: numeroONull(edicion.altura),
          objetivo: edicion.objetivo.trim() || null,
          lesiones: edicion.lesiones.trim() || null,
          alergias: edicion.alergias.trim() || null,
          condiciones: edicion.condiciones.trim() || null,
        })
      }}
    >
      <h2 className="titulo-seccion">Perfil de salud</h2>
      <label>Altura (cm)<input inputMode="decimal" value={edicion.altura} onChange={set('altura')} /></label>
      <label>Objetivo<input maxLength={200} value={edicion.objetivo} onChange={set('objetivo')} /></label>
      <label>Lesiones (cifrado)<textarea rows={2} maxLength={1000} value={edicion.lesiones} onChange={set('lesiones')} /></label>
      <label>Alergias (cifrado)<textarea rows={2} maxLength={1000} value={edicion.alergias} onChange={set('alergias')} /></label>
      <label>Condiciones médicas (cifrado)<textarea rows={2} maxLength={1000} value={edicion.condiciones} onChange={set('condiciones')} /></label>
      {guardar.isError && <p className="error">{guardar.error.message}</p>}
      <div className="fila-acciones">
        <button type="button" className="btn btn-sec" onClick={() => setEdicion(null)}>Cancelar</button>
        <button className="btn" disabled={guardar.isPending}>Guardar</button>
      </div>
    </form>
  )
}
