// Petit magasin de notifications, partagé par toute l'application (voir components/Toasts.tsx).
/** Petites notifications en bas à droite, qui disparaissent seules au bout de 6 s. */
export interface Toast {
  id: number
  tone: 'ok' | 'warn' | 'bad' | 'info'
  title: string
  text?: string
}

let toasts: Toast[] = []
let nextId = 1
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

export function notify(tone: Toast['tone'], title: string, text?: string): void {
  const toast = { id: nextId++, tone, title, text }
  toasts = [...toasts, toast].slice(-4)
  emit()
  setTimeout(() => dismiss(toast.id), 6000)
}

export function dismiss(id: number): void {
  toasts = toasts.filter((t) => t.id !== id)
  emit()
}

export const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => {
    listeners.delete(l)
  }
}

export const getToasts = (): Toast[] => toasts
