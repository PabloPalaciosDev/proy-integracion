export function Cargando() {
  return (
    <div className="pantalla-centro" role="status" aria-label="Cargando">
      <div className="spinner" />
    </div>
  )
}

export function ErrorCaja({ error, reintentar }: { error: Error; reintentar?: () => void }) {
  return (
    <div className="pantalla-centro">
      <p className="error">{error.message}</p>
      {reintentar && (
        <button className="btn btn-sec" onClick={() => reintentar()}>
          Reintentar
        </button>
      )}
    </div>
  )
}

export function BarraProgreso({ valor, max, etiqueta }: { valor: number; max: number; etiqueta?: string }) {
  const pct = max > 0 ? Math.min(100, Math.round((valor / max) * 100)) : 0
  return (
    <div
      className="barra"
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={etiqueta}
    >
      <div className="barra-relleno" style={{ width: `${pct}%` }} />
    </div>
  )
}
