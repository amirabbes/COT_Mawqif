import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { BlacklistEntry, Visit, VisitStatus } from '../api/types'
import { errorText, fmtDateTime, fmtDuration, fmtMoney, fromNow } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { CameraFeed } from './CameraFeed'
import { Icon } from './Icon'

const STATUS: Record<VisitStatus, { label: string; badge: 'ok' | 'info' | 'bad' }> = {
  inside: { label: 'À l\'intérieur', badge: 'ok' },
  exited: { label: 'Sorti', badge: 'info' },
  refused: { label: 'Refusé', badge: 'bad' },
}

type Filter = VisitStatus | 'all'

/** Contrôle d'accès : journal des passages (décisions du backend) et liste noire des plaques. */
export function Access({ data }: { data: AdminData }) {
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [visits, setVisits] = useState<Visit[]>([])
  const [blacklist, setBlacklist] = useState<BlacklistEntry[]>([])
  const [error, setError] = useState<string | null>(null)
  const [plate, setPlate] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const nameOf = (id: string) => data.parkings.find((p) => p.id === id)?.name ?? id
  // Dernier passage reçu en direct : le journal est rechargé juste après.
  const trigger = data.log.find((m) => m.type === 'visit_updated')?.ts
  const query = search.trim()

  useEffect(() => {
    let cancelled = false
    const timer = setTimeout(() => {
      api.listVisits({ status: filter === 'all' ? undefined : filter, plate: query || undefined, limit: 100 })
        .then((list) => { if (!cancelled) { setVisits(list); setError(null) } })
        .catch((e) => { if (!cancelled) setError(errorText(e)) })
    }, 300)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [filter, query, trigger])

  useEffect(() => {
    api.listBlacklist().then(setBlacklist).catch((e) => setError(errorText(e)))
  }, [])

  const blocked = new Set(blacklist.map((b) => b.plate))

  async function add(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setMessage(null)
    try {
      const entry = await api.addToBlacklist(plate, reason)
      setBlacklist((l) => [...l, entry].sort((a, b) => a.plate.localeCompare(b.plate)))
      setMessage({ kind: 'ok', text: `${entry.plate} ajoutée : elle sera refusée à la prochaine entrée.` })
      setPlate('')
      setReason('')
    } catch (err) {
      setMessage({ kind: 'error', text: errorText(err) })
    } finally {
      setBusy(false)
    }
  }

  async function remove(entry: BlacklistEntry) {
    if (!confirm(`Retirer ${entry.plate} de la liste noire ?`)) return
    setMessage(null)
    try {
      await api.removeFromBlacklist(entry.plate)
      setBlacklist((l) => l.filter((b) => b.plate !== entry.plate))
      setMessage({ kind: 'ok', text: `${entry.plate} retirée de la liste noire.` })
    } catch (err) {
      setMessage({ kind: 'error', text: errorText(err) })
    }
  }

  function prefill(v: Visit) {
    setPlate(v.plate)
    setReason('')
    setMessage(null)
    document.getElementById('blacklist-reason')?.focus()
  }

  return (
    <>
      <div className="page-title">
        <h1>Passages</h1>
        <span className="muted">Décisions d'accès du backend et liste noire</span>
      </div>

      {error && <div className="msg error"><Icon name="alert" /> {error}</div>}

      <CameraFeed />

      <section className="panel">
        <div className="panel-head">
          <h2><Icon name="gate" /> Journal des passages</h2>
          <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Rechercher une plaque…"
            aria-label="Rechercher une plaque" style={{ maxWidth: 220 }} />
          <div className="segmented" role="group" aria-label="Statut">
            {(['all', 'inside', 'exited', 'refused'] as const).map((f) => (
              <button key={f} className={filter === f ? 'active' : ''} onClick={() => setFilter(f)}>
                {f === 'all' ? 'Tous' : STATUS[f].label}
              </button>
            ))}
          </div>
        </div>
        {visits.length === 0 ? (
          <div className="empty">
            <div className="empty-icon"><Icon name="car" size={22} /></div>
            {query ? 'Aucun passage pour cette plaque (saisir la plaque complète, ex. 123 TUN 4567).' : 'Aucun passage. Lancez le simulateur pour en générer.'}
          </div>
        ) : (
          <div className="tablewrap">
            <table>
              <thead>
                <tr><th>Plaque</th><th>Statut</th><th>Décision</th><th>Entrée</th><th>Sortie</th><th>Durée</th><th>Montant</th><th /></tr>
              </thead>
              <tbody>
                {visits.map((v) => (
                  <tr key={v.id}>
                    <td className="mono">{v.plate}{data.parkings.length > 1 && <div className="muted small">{nameOf(v.parkingId)}</div>}</td>
                    <td><span className={`badge ${STATUS[v.status].badge}`}>{STATUS[v.status].label}</span></td>
                    <td className="small">{v.message ?? v.decision}</td>
                    <td className="small">{v.entryAt ? <span title={fmtDateTime(v.entryAt)}>{fromNow(v.entryAt)}</span> : '—'}</td>
                    <td className="small">{v.exitAt ? <span title={fmtDateTime(v.exitAt)}>{fromNow(v.exitAt)}</span> : '—'}</td>
                    <td className="small">{fmtDuration(v.durationSeconds)}</td>
                    <td className="small">{v.amount != null ? fmtMoney(v.amount) : '—'}</td>
                    <td>
                      {!blocked.has(v.plate) && v.decision !== 'invalid_plate' && (
                        <button className="ghost small" onClick={() => prefill(v)} title="Préremplir le formulaire de liste noire">
                          <Icon name="lock" size={14} /> Bloquer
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

      <section className="panel">
        <div className="panel-head">
          <h2><Icon name="shield" /> Liste noire</h2>
          <span className="count">{blacklist.length}</span>
        </div>
        <div className="muted small">
          Une plaque de la liste est refusée à l'entrée de tous les parkings, avec une alerte « Accès non autorisé ».
        </div>
        <form onSubmit={add} className="row" style={{ alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
          <label className="field" style={{ flex: '1 1 160px' }}>
            Plaque
            <input value={plate} onChange={(e) => setPlate(e.target.value)} placeholder="123 TUN 4567" required minLength={3} maxLength={20} />
          </label>
          <label className="field" style={{ flex: '3 1 240px' }}>
            Motif (3 à 200 caractères)
            <input id="blacklist-reason" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Ex. : impayés répétés, véhicule signalé…"
              required minLength={3} maxLength={200} />
          </label>
          <button className="danger" disabled={busy}><Icon name="plus" size={16} /> {busy ? 'Ajout…' : 'Ajouter'}</button>
        </form>
        {message && <div className={`msg ${message.kind} fade-in`}><Icon name={message.kind === 'ok' ? 'check' : 'alert'} /> {message.text}</div>}
        {blacklist.length > 0 && (
          <div className="list">
            {blacklist.map((b) => (
              <div key={b.plate} className="list-item">
                <div className="leading-icon bad"><Icon name="lock" /></div>
                <div className="grow">
                  <span className="title mono">{b.plate}</span>
                  <div className="muted small">
                    {b.reason}
                    {b.addedBy && ` · par ${b.addedBy}`}
                    {b.createdAt && <> · <span title={fmtDateTime(b.createdAt)}>{fromNow(b.createdAt)}</span></>}
                  </div>
                </div>
                <button className="secondary small" onClick={() => void remove(b)}><Icon name="x" size={14} /> Retirer</button>
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  )
}
