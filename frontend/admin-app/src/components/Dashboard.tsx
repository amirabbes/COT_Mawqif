import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Parking } from '../api/types'
import { errorText, fmtTime } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { Icon } from './Icon'
import { Insights } from './Insights'
import { LiveFeed } from './LiveFeed'
import { OccupancyChart } from './OccupancyChart'
import { ParkingLot } from './ParkingLot'

const COMMAND_LABEL = { sent: 'Envoyée', executed: 'Exécutée', rejected: 'Rejetée', expired: 'Expirée' } as const
const COMMAND_BADGE = { sent: 'warn', executed: 'ok', rejected: 'bad', expired: 'bad' } as const
const BARRIER = {
  open: { label: 'Barrière ouverte', badge: 'ok', icon: 'unlock' },
  closed: { label: 'Barrière fermée', badge: 'info', icon: 'lock' },
  unknown: { label: 'État inconnu', badge: 'warn', icon: 'alert' },
} as const

function level(free: number, total: number): 'ok' | 'warn' | 'bad' {
  if (free <= 0) return 'bad'
  return total > 0 && free / total < 0.2 ? 'warn' : 'ok'
}

function ParkingPanel({ parking, data }: { parking: Parking; data: AdminData }) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const slots = data.slots[parking.id] ?? []
  const lvl = level(parking.freeSlots, parking.totalSlots)
  const occupied = parking.totalSlots > 0 ? ((parking.totalSlots - parking.freeSlots) / parking.totalSlots) * 100 : 0
  const barrier = BARRIER[parking.barrierState]
  const counts = { occupied: slots.filter((s) => s.state === 'occupied').length, reserved: slots.filter((s) => s.state === 'reserved').length }

  async function open(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setMessage(null)
    try {
      const command = await api.openBarrier(parking.id, reason)
      data.addCommand(command)
      setMessage({ kind: 'ok', text: 'Commande signée envoyée. Le résultat apparaîtra dans « Commandes de barrière ».' })
      setReason('')
      setShowForm(false)
    } catch (err) {
      setMessage({ kind: 'error', text: errorText(err) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="panel fade-in">
      <div className="panel-head">
        <h2><Icon name="pin" /> {parking.name}</h2>
        <span className={`badge ${barrier.badge}`}>{barrier.label}</span>
      </div>

      <div className="row" style={{ gap: 24, alignItems: 'flex-end' }}>
        <div className={`availability ${lvl}`}>
          <b>{parking.freeSlots}</b>
          <span className="muted">/ {parking.totalSlots} libres</span>
        </div>
        <div className="meta" style={{ paddingBottom: 4 }}>
          <span>{counts.occupied} occupée{counts.occupied > 1 ? 's' : ''}</span>
          <span>{counts.reserved} réservée{counts.reserved > 1 ? 's' : ''}</span>
          <span>{Math.round(occupied)} % d'occupation</span>
        </div>
      </div>
      <div className={`meter ${lvl}`}><span style={{ width: `${occupied}%` }} /></div>

      <div className="legend">
        <span><i className="l-free" /> Libre</span>
        <span><i className="l-occupied" /> Occupée</span>
        <span><i className="l-reserved" /> Réservée</span>
      </div>
      <ParkingLot slots={slots} barrier={parking.barrierState} showPlates />

      {!showForm ? (
        <div className="row">
          <button className="secondary" onClick={() => { setShowForm(true); setMessage(null) }}>
            <Icon name="unlock" size={16} /> Ouverture manuelle de la barrière
          </button>
        </div>
      ) : (
        <form onSubmit={open} className="stack fade-in" style={{ padding: 14, borderRadius: 12, border: '1px dashed var(--line)', background: 'var(--surface-2)' }}>
          <label className="field">
            Motif de l'ouverture (journalisé, 3 à 200 caractères)
            <input value={reason} onChange={(e) => setReason(e.target.value)} minLength={3} maxLength={200} placeholder="Ex. : ticket illisible, véhicule de secours…" required autoFocus />
          </label>
          <div className="row">
            <button className="danger" disabled={busy}>
              <Icon name="zap" size={16} /> {busy ? 'Envoi…' : 'Ouvrir maintenant'}
            </button>
            <button type="button" className="secondary" onClick={() => setShowForm(false)}>Annuler</button>
          </div>
        </form>
      )}
      {message && <div className={`msg ${message.kind} fade-in`}><Icon name={message.kind === 'ok' ? 'check' : 'alert'} /> {message.text}</div>}
    </article>
  )
}

export function Dashboard({ data, onNavigate }: { data: AdminData; onNavigate: (tab: 'alerts' | 'things') => void }) {
  const free = data.parkings.reduce((n, p) => n + p.freeSlots, 0)
  const total = data.parkings.reduce((n, p) => n + p.totalSlots, 0)
  const occupancy = total ? Math.round(((total - free) / total) * 100) : 0
  const openAlerts = data.alerts.filter((a) => a.status === 'open').length
  const online = data.things.filter((t) => t.state === 'online').length

  return (
    <>
      <div className="page-title">
        <h1>Tableau de bord</h1>
        <span className="muted">Vue d'ensemble en temps réel</span>
      </div>

      <div className="kpis">
        <div className="card kpi">
          <div className="leading-icon ok"><Icon name="car" /></div>
          <div><b>{free}<span className="muted" style={{ fontSize: '0.9rem' }}> / {total}</span></b><span>places libres</span></div>
        </div>
        <div className="card kpi">
          <div className={`leading-icon ${occupancy >= 80 ? 'bad' : occupancy >= 60 ? 'warn' : ''}`}><Icon name="activity" /></div>
          <div><b>{occupancy} %</b><span>taux d'occupation</span></div>
        </div>
        <button className="card kpi secondary" style={{ textAlign: 'left', justifyContent: 'flex-start', fontWeight: 400 }} onClick={() => onNavigate('alerts')}>
          <div className={`leading-icon ${openAlerts ? 'warn' : 'ok'}`}><Icon name="bell" /></div>
          <div><b>{openAlerts}</b><span>alerte{openAlerts > 1 ? 's' : ''} ouverte{openAlerts > 1 ? 's' : ''}</span></div>
        </button>
        <button className="card kpi secondary" style={{ textAlign: 'left', justifyContent: 'flex-start', fontWeight: 400 }} onClick={() => onNavigate('things')}>
          <div className={`leading-icon ${online < data.things.length ? 'bad' : 'ok'}`}><Icon name="cpu" /></div>
          <div><b>{online}<span className="muted" style={{ fontSize: '0.9rem' }}> / {data.things.length}</span></b><span>objets en ligne</span></div>
        </button>
      </div>

      <Insights data={data} />

      <div className="dash-grid">
        <div className="stack" style={{ gap: 20 }}>
        {data.parkings.length === 0 && (
          <div className="panel empty">
            <div className="empty-icon"><Icon name="pin" size={22} /></div>
            Aucun parking. Le backend a-t-il créé les données de départ ?
          </div>
        )}
        {data.parkings.map((p) => (
          <ParkingPanel key={p.id} parking={p} data={data} />
        ))}
        <section className="panel">
          <div className="panel-head">
            <h2><Icon name="shield" /> Commandes de barrière</h2>
            <span className="count">{data.commands.length}</span>
          </div>
          {data.commands.length === 0 ? (
            <div className="muted">Aucune commande pendant cette session. Les ouvertures manuelles apparaîtront ici avec leur accusé de réception.</div>
          ) : (
            <div className="tablewrap">
              <table>
                <thead><tr><th>Statut</th><th>Objet</th><th>Émise</th><th>Expire</th></tr></thead>
                <tbody>
                  {data.commands.map((c) => (
                    <tr key={c.id}>
                      <td><span className={`badge ${COMMAND_BADGE[c.status]}`}>{COMMAND_LABEL[c.status]}</span></td>
                      <td className="mono small">{c.thingId}</td>
                      <td>{fmtTime(c.issuedAt)}</td>
                      <td>{fmtTime(c.expiresAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        </div>
        <aside className="dash-side">
          <OccupancyChart points={data.occupancy} />
          <LiveFeed log={data.log} parkings={data.parkings} />
        </aside>
      </div>
    </>
  )
}
