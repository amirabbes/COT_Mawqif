import type { LiveMessage, Parking } from '../api/types'
import { fmtTime } from '../format'
import { Icon } from './Icon'
import type { IconName } from './Icon'

/** Fil d'activité lisible : traduit les messages WebSocket en phrases (« Place 3 occupée · 123 TUN 4567 »). */
interface Item {
  key: string
  ts: string
  icon: IconName
  tone: 'ok' | 'bad' | 'warn' | 'info' | ''
  text: string
  sub?: string
}

const ALERT_LABEL: Record<string, string> = {
  parking_full: 'Parking complet',
  wrong_parking: 'Mauvais stationnement',
  plate_refused: 'Plaque refusée',
  thing_offline: 'Objet hors ligne',
  unauthorized_access: 'Accès non autorisé',
}

function describe(m: LiveMessage, i: number, nameOf: (id: string) => string): Item | null {
  const key = `${m.ts}-${i}`
  switch (m.type) {
    case 'slot_updated': {
      const s = m.data
      if (s.state === 'occupied') return { key, ts: m.ts, icon: 'car', tone: 'bad', text: `Place ${s.number} occupée`, sub: [s.plate, nameOf(s.parkingId)].filter(Boolean).join(' · ') }
      if (s.state === 'free') return { key, ts: m.ts, icon: 'check', tone: 'ok', text: `Place ${s.number} libérée`, sub: nameOf(s.parkingId) }
      return { key, ts: m.ts, icon: 'calendar', tone: 'warn', text: `Place ${s.number} réservée`, sub: nameOf(s.parkingId) }
    }
    case 'alert_created': {
      const a = m.data
      return { key, ts: m.ts, icon: 'bell', tone: a.type === 'parking_full' ? 'warn' : 'bad', text: ALERT_LABEL[a.type] ?? a.type,
        sub: [nameOf(a.parkingId), a.slot !== null ? `place ${a.slot}` : null, a.plate].filter(Boolean).join(' · ') }
    }
    case 'command_ack':
      return { key, ts: m.ts, icon: 'shield', tone: m.data.status === 'executed' ? 'ok' : m.data.status === 'sent' ? 'info' : 'bad',
        text: m.data.status === 'executed' ? 'Barrière ouverte (commande exécutée)' : m.data.status === 'sent' ? 'Commande de barrière envoyée' : 'Commande de barrière refusée',
        sub: m.data.thingId }
    case 'visit_updated': {
      const v = m.data
      const where = [v.plate, nameOf(v.parkingId)].join(' · ')
      if (v.status === 'inside') return { key, ts: m.ts, icon: 'unlock', tone: 'ok', text: `Entrée autorisée (${v.message ?? v.decision})`, sub: where }
      if (v.status === 'refused') return { key, ts: m.ts, icon: 'lock', tone: 'bad', text: `Entrée refusée (${v.message ?? v.decision})`, sub: where }
      const parts = [where, v.durationSeconds !== null ? `${Math.round(v.durationSeconds / 60)} min` : null,
        v.amount !== null ? `${v.amount.toFixed(3)} TND` : null]
      return { key, ts: m.ts, icon: 'arrow', tone: 'info', text: 'Sortie', sub: parts.filter(Boolean).join(' · ') }
    }
    case 'thing_status':
      // Les objets envoient un signe de vie à chaque mesure : on ne montre que les pertes de connexion.
      return m.data.state === 'offline'
        ? { key, ts: m.ts, icon: 'cpu', tone: 'bad', text: `${m.data.id} hors ligne`, sub: m.data.parkingId ? nameOf(m.data.parkingId) : undefined }
        : null
    default:
      return null
  }
}

export function LiveFeed({ log, parkings }: { log: LiveMessage[]; parkings: Parking[] }) {
  const nameOf = (id: string) => parkings.find((p) => p.id === id)?.name ?? id
  const items = log.map((m, i) => describe(m, i, nameOf)).filter((x): x is Item => x !== null).slice(0, 30)

  return (
    <section className="panel">
      <div className="panel-head">
        <h2><Icon name="activity" /> Activité en direct</h2>
      </div>
      {items.length === 0 ? (
        <div className="empty">
          <div className="empty-icon"><Icon name="activity" size={22} /></div>
          <span>Rien pour l'instant. Lancez <code>python simulator/simulator.py</code> pour voir les voitures arriver.</span>
        </div>
      ) : (
        <div className="feed">
          {items.map((it) => (
            <div key={it.key} className="feed-item fade-in">
              <span className={`dot ${it.tone}`}><Icon name={it.icon} size={16} /></span>
              <span className="txt">{it.text}{it.sub && <small>{it.sub}</small>}</span>
              <time>{fmtTime(it.ts)}</time>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
