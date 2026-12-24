// Formatage des dates et libellés communs à l'interface exploitant (français).

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })

/** « à l'instant », « il y a 5 min », « il y a 2 h », sinon la date. */
export function fromNow(iso: string | null): string {
  if (!iso) return '—'
  const s = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (s < 45) return "à l'instant"
  if (s < 3600) return `il y a ${Math.round(s / 60)} min`
  if (s < 86400) return `il y a ${Math.round(s / 3600)} h`
  return fmtDateTime(iso)
}

/** Durée lisible : « 42 s », « 12 min », « 2 h 05 ». */
export function fmtDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—' // l'API n'envoie pas les champs vides : absent = null
  if (seconds < 60) return `${seconds} s`
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min`
  return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`
}

/** Montant en dinars, au millime : « 4,000 TND ». */
export const fmtMoney = (tnd: number) =>
  `${tnd.toLocaleString('fr-FR', { minimumFractionDigits: 3, maximumFractionDigits: 3 })} TND`

/** Message lisible pour une erreur d'API. */
export function errorText(err: unknown): string {
  if (typeof err === 'object' && err !== null && 'status' in err && 'message' in err) {
    const { status, message } = err as { status: number; message: string }
    if (status === 403) return "Accès refusé : votre rôle ne permet pas cette action."
    if (status === 401) return 'Session expirée : reconnectez-vous.'
    return status ? `${message} (${status})` : message
  }
  return 'Erreur inattendue'
}

export const ROLE_LABEL: Record<string, string> = { DRIVER: 'Automobiliste', OPERATOR: 'Exploitant', ADMIN: 'Administrateur' }
