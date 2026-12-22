import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { api } from '../api/client'
import type { DiaIn, EjercicioIn, Programa, ProgramaIn } from '../api/types'

type EjEdit = EjercicioIn & { _key: string }
type DiaEdit = Omit<DiaIn, 'ejercicios'> & { _key: string; ejercicios: EjEdit[] }

let contador = 0
const nuevaKey = () => `k${++contador}`

function ejercicioVacio(orden: number): EjEdit {
  return {
    _key: nuevaKey(),
    orden,
    nombre: '',
    series: 3,
    reps_min: 8,
    reps_max: 12,
    rir_objetivo: 2,
    descanso_seg: 90,
    notas: null,
  }
}

function desdePrograma(p?: ProgramaIn): { nombre: string; semanas: number; dias: DiaEdit[] } {
  if (!p) return { nombre: '', semanas: 4, dias: [] }
  return {
    nombre: p.nombre,
    semanas: p.semanas_total,
    dias: p.dias.map((d) => ({
      ...d,
      _key: nuevaKey(),
      ejercicios: d.ejercicios.map((e) => ({ ...e, _key: nuevaKey() })),
    })),
  }
}

const numOrNull = (v: string) => (v.trim() === '' ? null : Number(v))

export function ProgramaEditor({
  programa,
  inicial: datosIniciales,
  origen,
}: {
  /** Programa existente a editar */
  programa?: Programa
  /** Datos para precargar un programa nuevo (p. ej. importado de Excel) */
  inicial?: ProgramaIn
  /** Nombre del archivo importado, para el aviso */
  origen?: string
}) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const inicial = desdePrograma(programa ?? datosIniciales)
  const [nombre, setNombre] = useState(inicial.nombre)
  const [semanas, setSemanas] = useState(inicial.semanas)
  const [dias, setDias] = useState<DiaEdit[]>(inicial.dias)
  const [semanaSel, setSemanaSel] = useState(1)
  // Sugerir nombres del catálogo: si coinciden, la atleta ve su "última vez" también en el programa
  const catalogo = useQuery({ queryKey: ['catalogo'], queryFn: api.catalogo, staleTime: 60 * 60_000 })

  const guardar = useMutation({
    mutationFn: () => {
      // Numera los días por orden dentro de cada semana y quita las claves internas
      const payload: ProgramaIn = {
        nombre: nombre.trim(),
        semanas_total: semanas,
        dias: Array.from({ length: semanas }, (_, i) => i + 1).flatMap((s) =>
          dias
            .filter((d) => d.semana === s)
            .map(({ _key: _k, ejercicios, ...d }, i) => ({
              ...d,
              numero_dia: i + 1,
              url_playlist: d.url_playlist?.trim() || null,
              ejercicios: ejercicios.map(({ _key: _e, ...e }, j) => ({ ...e, orden: j + 1 })),
            })),
        ),
      }
      return programa ? api.editarPrograma(programa.id, payload) : api.crearPrograma(payload)
    },
    onSuccess: (p) => {
      void qc.invalidateQueries({ queryKey: ['programas'] })
      qc.setQueryData(['programa', String(p.id)], p)
      navigate('/admin')
    },
  })

  const diasSemana = dias.filter((d) => d.semana === semanaSel)
  const diasFuera = dias.filter((d) => d.semana > semanas).length

  function actualizarDia(key: string, cambios: Partial<DiaEdit>) {
    setDias((ds) => ds.map((d) => (d._key === key ? { ...d, ...cambios } : d)))
  }
  function actualizarEj(diaKey: string, ejKey: string, cambios: Partial<EjEdit>) {
    setDias((ds) =>
      ds.map((d) =>
        d._key === diaKey
          ? { ...d, ejercicios: d.ejercicios.map((e) => (e._key === ejKey ? { ...e, ...cambios } : e)) }
          : d,
      ),
    )
  }
  function moverEj(diaKey: string, idx: number, delta: number) {
    setDias((ds) =>
      ds.map((d) => {
        if (d._key !== diaKey) return d
        const ej = [...d.ejercicios]
        const j = idx + delta
        if (j < 0 || j >= ej.length) return d
        ;[ej[idx], ej[j]] = [ej[j], ej[idx]]
        return { ...d, ejercicios: ej }
      }),
    )
  }
  function agregarDia() {
    setDias((ds) => [
      ...ds,
      {
        _key: nuevaKey(),
        semana: semanaSel,
        numero_dia: diasSemana.length + 1,
        nombre: `Día ${diasSemana.length + 1}`,
        url_playlist: null,
        notas: null,
        ejercicios: [ejercicioVacio(1)],
      },
    ])
  }
  function copiarSemanaATodas() {
    if (!window.confirm(`¿Copiar la semana ${semanaSel} a todas las demás? Se reemplazan sus días.`)) return
    setDias((ds) => {
      const base = ds.filter((d) => d.semana === semanaSel)
      const copias: DiaEdit[] = []
      for (let s = 1; s <= semanas; s++) {
        if (s === semanaSel) continue
        for (const d of base) {
          copias.push({
            ...d,
            id: undefined,
            _key: nuevaKey(),
            semana: s,
            ejercicios: d.ejercicios.map((e) => ({ ...e, id: undefined, _key: nuevaKey() })),
          })
        }
      }
      return [...base, ...copias]
    })
  }

  return (
    <div className="pagina">
      <h1 className="titulo-grande">{programa ? 'Editar programa' : 'Nuevo programa'}</h1>
      {origen && (
        <div className="aviso-importado" role="status">
          <strong>📥 Importado de “{origen}”.</strong> Revisa las semanas y pulsa <em>Guardar programa</em>; aún
          no se ha guardado nada.
        </div>
      )}
      <datalist id="catalogo-ejercicios">
        {catalogo.data?.map((c) => <option key={c.id} value={c.nombre} />)}
      </datalist>
      <div className="tarjeta form">
        <label>
          Nombre
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ej.: Glúteo y fuerza" />
        </label>
        <label>
          Semanas
          <input
            type="number"
            min={1}
            max={104}
            value={semanas}
            onChange={(e) => {
              const n = Math.max(1, Math.min(104, Number(e.target.value) || 1))
              setSemanas(n)
              if (semanaSel > n) setSemanaSel(n)
            }}
          />
        </label>
        {diasFuera > 0 && (
          <p className="aviso">Hay {diasFuera} días en semanas fuera del rango; no se guardarán.</p>
        )}
      </div>

      <div className="chips-semanas" role="tablist" aria-label="Semana">
        {Array.from({ length: semanas }, (_, i) => i + 1).map((s) => (
          <button
            key={s}
            role="tab"
            aria-selected={s === semanaSel}
            className={`chip ${s === semanaSel ? 'activo' : ''}`}
            onClick={() => setSemanaSel(s)}
          >
            S{s} <small>({dias.filter((d) => d.semana === s).length})</small>
          </button>
        ))}
      </div>

      {diasSemana.map((d, di) => (
        <section key={d._key} className="tarjeta form dia-editor">
          <div className="fila-entre">
            <h2>Día {di + 1}</h2>
            <button
              className="btn btn-peligro btn-chico"
              onClick={() => setDias((ds) => ds.filter((x) => x._key !== d._key))}
            >
              Quitar día
            </button>
          </div>
          <label>
            Nombre del día
            <input value={d.nombre} onChange={(e) => actualizarDia(d._key, { nombre: e.target.value })} />
          </label>
          <label>
            URL de la playlist
            <input
              type="url"
              value={d.url_playlist ?? ''}
              placeholder="https://open.spotify.com/…"
              onChange={(e) => actualizarDia(d._key, { url_playlist: e.target.value })}
            />
          </label>
          <label>
            Notas del día
            <textarea
              rows={2}
              value={d.notas ?? ''}
              onChange={(e) => actualizarDia(d._key, { notas: e.target.value || null })}
            />
          </label>

          <h3>Ejercicios</h3>
          {d.ejercicios.map((e, ei) => (
            <div key={e._key} className="ej-editor">
              <div className="fila-entre">
                <input
                  className="ej-nombre"
                  list="catalogo-ejercicios"
                  aria-label="Nombre del ejercicio"
                  placeholder="Nombre del ejercicio"
                  value={e.nombre}
                  onChange={(ev) => actualizarEj(d._key, e._key, { nombre: ev.target.value })}
                />
                <div className="ej-botones">
                  <button type="button" aria-label="Subir" onClick={() => moverEj(d._key, ei, -1)}>↑</button>
                  <button type="button" aria-label="Bajar" onClick={() => moverEj(d._key, ei, 1)}>↓</button>
                  <button
                    type="button"
                    aria-label="Quitar ejercicio"
                    onClick={() =>
                      actualizarDia(d._key, { ejercicios: d.ejercicios.filter((x) => x._key !== e._key) })
                    }
                  >
                    ✕
                  </button>
                </div>
              </div>
              <div className="ej-numeros">
                <label>
                  Series
                  <input
                    type="number"
                    min={1}
                    value={e.series}
                    onChange={(ev) => actualizarEj(d._key, e._key, { series: Number(ev.target.value) || 1 })}
                  />
                </label>
                <label>
                  Reps mín
                  <input
                    type="number"
                    min={0}
                    value={e.reps_min}
                    onChange={(ev) => actualizarEj(d._key, e._key, { reps_min: Number(ev.target.value) || 0 })}
                  />
                </label>
                <label>
                  Reps máx
                  <input
                    type="number"
                    min={0}
                    value={e.reps_max}
                    onChange={(ev) => actualizarEj(d._key, e._key, { reps_max: Number(ev.target.value) || 0 })}
                  />
                </label>
                <label>
                  RIR
                  <input
                    type="number"
                    min={0}
                    max={10}
                    value={e.rir_objetivo ?? ''}
                    onChange={(ev) => actualizarEj(d._key, e._key, { rir_objetivo: numOrNull(ev.target.value) })}
                  />
                </label>
                <label>
                  Descanso s
                  <input
                    type="number"
                    min={0}
                    step={15}
                    value={e.descanso_seg ?? ''}
                    onChange={(ev) => actualizarEj(d._key, e._key, { descanso_seg: numOrNull(ev.target.value) })}
                  />
                </label>
              </div>
              <input
                aria-label="Notas del ejercicio"
                placeholder="Notas (técnica, tempo…)"
                value={e.notas ?? ''}
                onChange={(ev) => actualizarEj(d._key, e._key, { notas: ev.target.value || null })}
              />
            </div>
          ))}
          <button
            type="button"
            className="btn btn-sec btn-chico"
            onClick={() =>
              actualizarDia(d._key, { ejercicios: [...d.ejercicios, ejercicioVacio(d.ejercicios.length + 1)] })
            }
          >
            + Ejercicio
          </button>
        </section>
      ))}

      <div className="fila-acciones">
        <button className="btn btn-sec" onClick={agregarDia} disabled={diasSemana.length >= 7}>
          + Día en semana {semanaSel}
        </button>
        {semanas > 1 && diasSemana.length > 0 && (
          <button className="btn btn-sec" onClick={copiarSemanaATodas}>
            Copiar S{semanaSel} a todas
          </button>
        )}
      </div>

      <div className="pie-fijo">
        {guardar.isError && <p className="error">{guardar.error.message}</p>}
        <div className="fila-acciones">
          <button className="btn btn-sec" onClick={() => navigate('/admin')}>
            Cancelar
          </button>
          <button
            className="btn btn-brillo"
            onClick={() => guardar.mutate()}
            disabled={guardar.isPending || !nombre.trim()}
          >
            {guardar.isPending ? 'Guardando…' : 'Guardar programa'}
          </button>
        </div>
      </div>
    </div>
  )
}
