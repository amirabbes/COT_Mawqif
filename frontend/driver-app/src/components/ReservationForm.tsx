import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError } from '../api/client'
import type { Parking, Reservation } from '../api/types'
import { notify } from '../toast'
import { Icon } from './Icon'

interface Props {
  parkings: Parking[]
  loggedIn: boolean
  /** Parking choisi (depuis une carte « Réserver ici » ou la liste). Vide : le premier parking. */
  parkingId: string
  onParkingChange: (id: string) => void
}

type Result = { kind: 'ok' | 'error'; text: string }

const STATUS_LABEL = { active: 'Active', used: 'Utilisée', cancelled: 'Annulée', expired: 'Expirée' } as const
const STATUS_BADGE = { active: 'ok', used: 'info', cancelled: 'bad', expired: 'warn' } as const
const DURATIONS = [1, 2, 4, 8] as const

/** Valeur "datetime-local" (heure locale) pour une date. */
function toLocalInput(d: Date): string {
  const copy = new Date(d)
  copy.setMinutes(copy.getMinutes() - copy.getTimezoneOffset())
  return copy.toISOString().slice(0, 16)
}
const inHours = (h: number) => toLocalInput(new Date(Date.now() + h * 3_600_000))

const fmt = (iso: string) =>
  new Date(iso).toLocaleString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
const sameDay = (a: string, b: string) => new Date(a).toDateString() === new Date(b).toDateString()

const errorText = (err: unknown) => {
  if (!(err instanceof ApiError)) return 'Erreur inattendue'
  if (err.status === 401) return 'Votre session a expiré : reconnectez-vous.'
  if (err.status === 409) return `Créneau indisponible : ${err.message}`
  return err.message
}

/** Réserver une place et gérer mes réservations. */
export function ReservationForm({ parkings, loggedIn, parkingId, onParkingChange }: Props) {
  const [plate, setPlate] = useState('')
  const [from, setFrom] = useState(() => inHours(1))
  const [to, setTo] = useState(() => inHours(3))
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Result | null>(null)
  const [mine, setMine] = useState<Reservation[]>([])
  const [reload, setReload] = useState(0)

  const effectiveParking = parkingId || parkings[0]?.id || ''
  const nameOf = (id: string) => parkings.find((p) => p.id === id)?.name ?? id
  const invalidPeriod = new Date(to) <= new Date(from)

  useEffect(() => {
    let cancelled = false
    const load = loggedIn ? api.listReservations() : Promise.resolve([] as Reservation[])
    load
      .then((list) => { if (!cancelled) setMine(list) })
      .catch((e: unknown) => { if (!cancelled) setResult({ kind: 'error', text: errorText(e) }) })
    return () => { cancelled = true }
  }, [loggedIn, reload])

  function setDuration(hours: number) {
    setTo(toLocalInput(new Date(new Date(from).getTime() + hours * 3_600_000)))
  }
  const currentHours = Math.round((new Date(to).getTime() - new Date(from).getTime()) / 3_600_000)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (invalidPeriod) return
    setBusy(true)
    setResult(null)
    try {
      const created = await api.createReservation({
        parkingId: effectiveParking,
        plate: plate.trim().toUpperCase(),
        from: new Date(from).toISOString(),
        to: new Date(to).toISOString(),
      })
      setResult({ kind: 'ok', text: `Place réservée à ${nameOf(created.parkingId)} pour ${created.plate}.` })
      notify('ok', 'Réservation confirmée', `${nameOf(created.parkingId)} · ${created.plate}`)
      setReload((n) => n + 1)
    } catch (err) {
      setResult({ kind: 'error', text: errorText(err) })
    } finally {
      setBusy(false)
    }
  }

  async function cancel(id: string) {
    if (!window.confirm('Annuler cette réservation ?')) return
    setResult(null)
    try {
      await api.cancelReservation(id)
      setReload((n) => n + 1)
    } catch (err) {
      setResult({ kind: 'error', text: errorText(err) })
    }
  }

  const sorted = [...mine].sort((a, b) => Number(b.status === 'active') - Number(a.status === 'active') || b.from.localeCompare(a.from))

  return (
    <>
      <section className="panel" id="reserver" style={{ scrollMarginTop: 90 }}>
        <div className="panel-head">
          <h2><Icon name="calendar" /> Réserver une place</h2>
        </div>
        {!loggedIn && (
          <div className="msg info"><Icon name="info" /> Connectez-vous pour réserver une place.</div>
        )}
        <form onSubmit={submit} className="stack">
          <label className="field">
            Parking
            <select value={effectiveParking} onChange={(e) => onParkingChange(e.target.value)} disabled={parkings.length === 0}>
              {parkings.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} — {p.freeSlots > 0 ? `${p.freeSlots} libre${p.freeSlots > 1 ? 's' : ''}` : 'complet'}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Plaque d'immatriculation
            <input
              className="plate-input"
              value={plate}
              onChange={(e) => setPlate(e.target.value)}
              placeholder="123 TUN 4567"
              autoComplete="off"
              required
            />
          </label>
          <div className="stack">
            <label className="field">
              Arrivée
              <input type="datetime-local" value={from} onChange={(e) => setFrom(e.target.value)} required />
            </label>
            <label className="field">
              Départ
              <input type="datetime-local" value={to} min={from} onChange={(e) => setTo(e.target.value)} required />
            </label>
          </div>
          <div className="chips" aria-label="Durée">
            {DURATIONS.map((h) => (
              <button type="button" key={h} className={`chip ${currentHours === h ? 'active' : ''}`} onClick={() => setDuration(h)}>
                {h} h
              </button>
            ))}
          </div>
          {invalidPeriod && <div className="msg error"><Icon name="alert" /> Le départ doit être après l'arrivée.</div>}
          {result && (
            <div className={`msg ${result.kind} fade-in`}>
              <Icon name={result.kind === 'ok' ? 'check' : 'alert'} /> {result.text}
            </div>
          )}
          <button className="block" disabled={!loggedIn || busy || invalidPeriod || !effectiveParking}>
            {busy ? 'Réservation…' : 'Confirmer la réservation'}
          </button>
        </form>
      </section>

      {loggedIn && (
        <section className="panel">
          <div className="panel-head">
            <h2><Icon name="car" /> Mes réservations</h2>
            <span className="count">{mine.length}</span>
            <button className="ghost small" onClick={() => setReload((n) => n + 1)} title="Actualiser" aria-label="Actualiser">
              <Icon name="refresh" size={16} />
            </button>
          </div>
          {mine.length === 0 && (
            <div className="empty">
              <div className="empty-icon"><Icon name="calendar" size={22} /></div>
              Aucune réservation pour l'instant.
            </div>
          )}
          <div className="list">
            {sorted.map((r) => (
              <div key={r.id} className="list-item fade-in" style={{ alignItems: 'flex-start' }}>
                <div className={`leading-icon ${r.status === 'active' ? '' : 'muted'}`}><Icon name="car" /></div>
                <div className="grow stack" style={{ gap: 4 }}>
                  <div className="row between" style={{ gap: 6 }}>
                    <span className="title">{nameOf(r.parkingId)}</span>
                    <span className={`badge ${STATUS_BADGE[r.status]}`}>{STATUS_LABEL[r.status]}</span>
                  </div>
                  <span className="mono small" style={{ fontWeight: 700 }}>{r.plate}</span>
                  <span className="muted small">
                    {fmt(r.from)} → {sameDay(r.from, r.to) ? fmtTime(r.to) : fmt(r.to)}
                  </span>
                  {r.status === 'active' && (
                    <div>
                      <button className="ghost small" style={{ color: 'var(--bad)', paddingLeft: 0 }} onClick={() => void cancel(r.id)}>
                        <Icon name="x" size={14} /> Annuler
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  )
}
