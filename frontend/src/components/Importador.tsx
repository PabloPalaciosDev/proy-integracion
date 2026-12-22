import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api } from '../api/client'
import type { ProgramaIn } from '../api/types'

/** Estado de navegación con el que el editor recibe un programa importado. */
export interface EstadoImportado {
  importado: ProgramaIn
  archivo: string
}

export function Importador() {
  const navigate = useNavigate()
  const [abierto, setAbierto] = useState(false)
  const [archivo, setArchivo] = useState<File | null>(null)
  const [nombre, setNombre] = useState('')
  const [semanas, setSemanas] = useState('')
  const [repetir, setRepetir] = useState(true)

  const importar = useMutation({
    mutationFn: () =>
      api.importarPrograma(archivo!, {
        nombre: nombre.trim(),
        semanas: semanas ? Number(semanas) : null,
        repetir,
      }),
    onSuccess: (programa) => {
      const estado: EstadoImportado = { importado: programa, archivo: archivo!.name }
      navigate('/admin/programa/nuevo', { state: estado })
    },
  })

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (archivo) importar.mutate()
  }

  if (!abierto) {
    return (
      <button className="btn btn-sec" onClick={() => setAbierto(true)}>
        📥 Importar desde Excel o CSV
      </button>
    )
  }

  const errores = importar.error instanceof ApiError ? importar.error.detalles : []

  return (
    <section className="tarjeta form importador">
      <div className="fila-entre">
        <h2 className="titulo-seccion">Importar programa</h2>
        <button className="btn btn-sec btn-chico" onClick={() => setAbierto(false)}>
          Cerrar
        </button>
      </div>

      <p className="muted pequeño">
        Llena la plantilla (una fila por ejercicio), súbela y revisa el programa antes de guardarlo.
      </p>
      <div className="fila-acciones">
        <a className="btn btn-sec btn-chico" href={api.urlPlantilla('xlsx')} download>
          ⬇ Plantilla Excel
        </a>
        <a className="btn btn-sec btn-chico" href={api.urlPlantilla('csv')} download>
          ⬇ Plantilla CSV
        </a>
      </div>

      <form className="form" onSubmit={enviar}>
        <label className="selector-archivo">
          Archivo (.xlsx o .csv)
          <input
            type="file"
            accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null
              setArchivo(f)
              if (f && !nombre) setNombre(f.name.replace(/\.(xlsx|csv)$/i, '').replace(/[_-]+/g, ' '))
              importar.reset()
            }}
            required
          />
        </label>
        <div className="fila-2">
          <label>
            Nombre
            <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Del archivo" />
          </label>
          <label>
            Semanas
            <input
              type="number"
              min={1}
              max={104}
              value={semanas}
              onChange={(e) => setSemanas(e.target.value)}
              placeholder="Las del archivo"
            />
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={repetir} onChange={(e) => setRepetir(e.target.checked)} />
          <span>Repetir las semanas del archivo hasta completar el programa</span>
        </label>

        {importar.isError && (
          <div className="caja-error" role="alert">
            <strong>{importar.error.message}</strong>
            {errores.length > 0 && (
              <ul>
                {errores.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        <button className="btn btn-brillo" disabled={!archivo || importar.isPending}>
          {importar.isPending ? 'Leyendo…' : 'Leer archivo y revisar'}
        </button>
      </form>
    </section>
  )
}
