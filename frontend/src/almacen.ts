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

/**
 * Al cerrar sesión: borra los borradores locales y la caché offline de respuestas de la API, para que
 * otra persona en el mismo dispositivo no vea ni herede datos de la cuenta anterior.
 */
export async function limpiarDatosLocales(): Promise<void> {
  try {
    for (const k of Object.keys(localStorage)) {
      if (k.startsWith('gym-')) localStorage.removeItem(k)
    }
  } catch {
    /* almacenamiento no disponible */
  }
  try {
    if ('caches' in window) await caches.delete('api-offline')
  } catch {
    /* Cache Storage no disponible */
  }
}
