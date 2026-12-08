import { useState } from 'react'
import type { LiveMessage } from '../api/types'
import { fmtTime } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { Icon } from './Icon'

const TYPE_BADGE: Record<LiveMessage['type'], string> = {
  parking_updated: 'info',
  slot_updated: 'ok',
  thing_status: '',
  alert_created: 'bad',
  command_ack: 'warn',
  visit_updated: 'info',
}

/** Flux brut des messages WebSocket : pratique pour vérifier que le simulateur et le backend communiquent. */
export function EventLog({ data }: { data: AdminData }) {
  const [hidden, setHidden] = useState<Set<LiveMessage['type']>>(new Set())
  const types = Object.keys(TYPE_BADGE) as LiveMessage['type'][]
  const shown = data.log.filter((m) => !hidden.has(m.type))

  function toggle(type: LiveMessage['type']) {
    setHidden((current) => {
      const next = new Set(current)
      if (next.has(type)) next.delete(type)
      else next.add(type)
      return next
    })
  }

  return (
    <>
      <div className="page-title">
        <h1>Flux temps réel</h1>
        <span className="muted">{data.log.length} derniers messages WebSocket</span>
      </div>
      <section className="panel">
        <div className="chips">
          {types.map((t) => (
            <button key={t} className={`chip ${hidden.has(t) ? '' : 'active'}`} onClick={() => toggle(t)}>
              {t} ({data.log.filter((m) => m.type === t).length})
            </button>
          ))}
        </div>
        {shown.length === 0 ? (
          <div className="empty">
            <div className="empty-icon"><Icon name="activity" size={22} /></div>
            <span>En attente d'événements… lancez <code>python simulator/simulator.py</code>.</span>
          </div>
        ) : (
          <div className="log">
            {shown.map((m, i) => (
              <div key={`${m.ts}-${i}`} className="log-line">
                <b>{fmtTime(m.ts)}</b>
                <span><span className={`badge plain ${TYPE_BADGE[m.type]}`}>{m.type}</span></span>
                <span className="data">{JSON.stringify(m.data)}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  )
}
