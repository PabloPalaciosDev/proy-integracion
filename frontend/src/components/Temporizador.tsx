import { useEffect, useState } from 'react'

/** Temporizador de descanso: un toque inicia la cuenta atrás, otro la cancela. */
export function Temporizador({ segundos }: { segundos: number }) {
  const [fin, setFin] = useState<number | null>(null)
  const [ahora, setAhora] = useState(() => Date.now())

  useEffect(() => {
    if (fin === null) return
    const id = window.setInterval(() => {
      const t = Date.now()
      setAhora(t)
      if (t >= fin) {
        setFin(null)
        navigator.vibrate?.([200, 100, 200])
      }
    }, 250)
    return () => window.clearInterval(id)
  }, [fin])

  const restante = fin === null ? segundos : Math.max(0, Math.ceil((fin - ahora) / 1000))
  const mm = Math.floor(restante / 60)
  const ss = String(restante % 60).padStart(2, '0')

  return (
    <button
      type="button"
      className={`chip chip-timer ${fin !== null ? 'activo' : ''}`}
      onClick={() => {
        if (fin !== null) {
          setFin(null)
        } else {
          const t = Date.now()
          setAhora(t)
          setFin(t + segundos * 1000)
        }
      }}
      aria-label={fin !== null ? 'Cancelar descanso' : `Iniciar descanso de ${segundos} segundos`}
    >
      ⏱ {fin !== null ? `${mm}:${ss}` : `Descanso ${mm > 0 ? `${mm}:${ss}` : `${segundos}s`}`}
    </button>
  )
}
