import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Parking, Reservation } from '../api/types'
import { errorText, fmtDateTime } from '../format'
import { Icon } from './Icon'

const STATUS_LABEL = { active: 'Active', used: 'Utilisée', cancelled: 'Annulée', expired: 'Expirée' } as const
const STATUS_BADGE = { active: 'ok', used: 'info', cancelled: 'bad', expired: 'warn' } as const
type Filter = Reservation['status'] | 'all'

/** Toutes les réservations (l'exploitant peut aussi les annuler). */
export function Reservations({ parkings }: { parkings: Parking[] }) {
  const [list, setList] = useState<Reservation[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)
  const [filter, setFilter] = useState<Filter>('active')
  const [search, setSearch] = useState('')
  const nameOf = (id: string) => parkings.find((p) => p.id === id)?.name ?? id

  useEffect(() => {
    let cancelled = false
    api.listReservations()
      .then((l) => { if (!cancelled) { setList(l); setError(null) } })
      .catch((e: unknown) => { if (!cancelled) setError(errorText(e)) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [reload])

  async function cancel(id: string) {
    if (!window.confirm('Annuler cette réservation ?')) return
    setError(null)
    try {
      await api.cancelReservation(id)
      setReload((n) => n + 1)
    } catch (err) {
      setError(errorText(err))
    }
  }

  const q = search.trim().toLowerCase()
  const shown = list
    .filter((r) => filter === 'all' || r.status === filter)
    .filter((r) => !q || r.plate.toLowerCase().includes(q) || (r.owner ?? '').toLowerCase().includes(q) || nameOf(r.parkingId).toLowerCase().includes(q))
    .sort((a, b) => b.from.localeCompare(a.from))
  const count = (s: Filter) => (s === 'all' ? list.length : list.filter((r) => r.status === s).length)

  return (
    <>
      <div className="page-title">
        <h1>Réservations</h1>
        <button className="secondary" onClick={() => setReload((n) => n + 1)}>
          <Icon name="refresh" size={16} /> Actualiser
        </button>
      </div>

      <section className="panel">
        <div className="row between">
          <div className="chips">
            {(['active', 'used', 'expired', 'cancelled', 'all'] as const).map((s) => (
              <button key={s} className={`chip ${filter === s ? 'active' : ''}`} onClick={() => setFilter(s)}>
                {s === 'all' ? 'Toutes' : STATUS_LABEL[s]} ({count(s)})
              </button>
            ))}
          </div>
          <input type="search" placeholder="Plaque, compte ou parking…" value={search} onChange={(e) => setSearch(e.target.value)} style={{ maxWidth: 260 }} />
        </div>

        {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
        {loading && <div className="muted">Chargement…</div>}
        {!loading && shown.length === 0 && (
          <div className="empty">
            <div className="empty-icon"><Icon name="calendar" size={22} /></div>
            Aucune réservation dans cette catégorie.
          </div>
        )}
        {shown.length > 0 && (
          <div className="tablewrap">
            <table>
              <thead><tr><th>Compte</th><th>Parking</th><th>Plaque</th><th>Période</th><th>Statut</th><th /></tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id}>
                    <td>{r.owner ?? '—'}</td>
                    <td>{nameOf(r.parkingId)}</td>
                    <td className="mono" style={{ fontWeight: 700 }}>{r.plate}</td>
                    <td className="small">{fmtDateTime(r.from)} → {fmtDateTime(r.to)}</td>
                    <td><span className={`badge ${STATUS_BADGE[r.status]}`}>{STATUS_LABEL[r.status]}</span></td>
                    <td style={{ textAlign: 'right' }}>
                      {r.status === 'active' && (
                        <button className="ghost small" style={{ color: 'var(--bad)' }} onClick={() => void cancel(r.id)}>
                          <Icon name="x" size={14} /> Annuler
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
