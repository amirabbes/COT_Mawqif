import { useSyncExternalStore } from 'react'
import { dismiss, getToasts, subscribe } from '../toast'
import { Icon } from './Icon'

/** Petites notifications en bas à droite, qui disparaissent seules au bout de 6 s. */
export function Toasts() {
  const list = useSyncExternalStore(subscribe, getToasts)
  return (
    <div className="toasts" role="status" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.tone}`}>
          <Icon name={t.tone === 'ok' ? 'check' : t.tone === 'info' ? 'info' : 'alert'} />
          <div className="grow">
            <b>{t.title}</b>
            {t.text && <span>{t.text}</span>}
          </div>
          <button onClick={() => dismiss(t.id)} aria-label="Fermer"><Icon name="x" size={14} /></button>
        </div>
      ))}
    </div>
  )
}
