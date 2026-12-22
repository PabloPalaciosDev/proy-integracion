// Borradores en localStorage: si se pierde la conexión en el gym no se pierde lo anotado.

export const claveBorradorLibre = (sesionId: number) => `gym-libre-${sesionId}`
export const claveInicio = (sesionId: number) => `gym-inicio-${sesionId}`

export function leerLS<T>(k: string): T | null {
  try {
    const v = localStorage.getItem(k)
    return v ? (JSON.parse(v) as T) : null
  } catch {
    return null
  }
}

export function escribirLS(k: string, v: unknown) {
  try {
    if (v === null) localStorage.removeItem(k)
    else localStorage.setItem(k, JSON.stringify(v))
  } catch {
    /* almacenamiento no disponible */
  }
}
