const DIAS = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb']
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

/** "2026-11-20" -> Date local (sin desfase de zona horaria) */
export function parseFecha(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function formatFecha(iso: string, conDia = true): string {
  const f = parseFecha(iso)
  const base = `${f.getDate()} ${MESES[f.getMonth()]}`
  return conDia ? `${DIAS[f.getDay()]} ${base}` : base
}

export function hoyISO(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function rangoReps(min: number, max: number): string {
  return min === max ? `${min}` : `${min}–${max}`
}

export function numeroONull(v: string): number | null {
  if (v.trim() === '') return null
  const n = Number(v.replace(',', '.'))
  return Number.isFinite(n) ? n : null
}

export function formatKg(n: number | null | undefined): string {
  if (n === null || n === undefined) return '—'
  return `${Number.isInteger(n) ? n : n.toFixed(1)} kg`
}
