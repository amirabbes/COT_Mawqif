import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { DriverNotification, Evidence, ExplainResponse } from '../api/types'
import { Icon } from './Icon'

/** Rechargement de secours si le WebSocket est coupé. */
const POLL_MS = 60_000

const fmt = (iso: string) => new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })

function errorText(err: unknown, what: string): string {
  if (err instanceof ApiError && err.status === 0) return `${what} : service injoignable.`
  return err instanceof Error ? `${what} : ${err.message}` : `${what} : erreur inattendue.`
}

interface Props {
  /** Identifiant du compte connecté (sujet du jeton), pour reconnaître les signaux qui le concernent. */
  ownerId: string | null
  signal: { ownerId: string; n: number } | null
  onUnread: (count: number) => void
}

/**
 * Notifications de l'automobiliste : un incident lié à la plaque de l'une de ses réservations (mauvais stationnement
 * avec photo horodatée, entrée refusée...). Le bouton « Expliquer » demande à l'agent IA une explication et les
 * actions à suivre ; l'agent ne fait que lire.
 */
export function Notifications({ ownerId, signal, onUnread }: Props) {
  const [items, setItems] = useState<DriverNotification[]>([])
  const [error, setError] = useState<string | null>(null)
  const [open, setOpen] = useState<string | null>(null)

  // Les mises à jour d'état se font dans les rappels de la promesse (jamais pendant l'effet lui-même).
  const load = useCallback(() => api.listNotifications()
    .then((list) => {
      setItems(list)
      setError(null)
      onUnread(list.filter((n) => !n.readAt).length)
    })
    .catch((err: unknown) => setError(errorText(err, 'Notifications'))), [onUnread])

  useEffect(() => {
    void load()
    const timer = setInterval(() => void load(), POLL_MS)
    return () => clearInterval(timer)
  }, [load])

  // Signal temps réel : seulement s'il nous concerne.
  useEffect(() => {
    if (signal && ownerId && signal.ownerId === ownerId) void load()
  }, [signal, ownerId, load])

  async function toggle(n: DriverNotification) {
    setOpen(open === n.id ? null : n.id)
    if (!n.readAt) {
      try {
        const updated = await api.markNotificationRead(n.id)
        const next = items.map((i) => (i.id === n.id ? updated : i))
        setItems(next)
        onUnread(next.filter((i) => !i.readAt).length)
      } catch {
        /* pas grave : elle restera « non lue » */
      }
    }
  }

  const unread = items.filter((n) => !n.readAt).length

  return (
    <section className="panel" id="notifications" aria-labelledby="notifications-title">
      <div className="panel-head">
        <h2 id="notifications-title"><Icon name="bell" /> Notifications</h2>
        {unread > 0 && <span className="badge bad">{unread} non lue{unread > 1 ? 's' : ''}</span>}
      </div>
      {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
      {!error && items.length === 0 && (
        <div className="muted small">
          Aucune notification. Vous serez prévenu ici si un incident concerne la plaque d'une de vos réservations.
        </div>
      )}
      <div className="list">
        {items.map((n) => (
          <div key={n.id} className={`notif ${n.readAt ? '' : 'unread'}`}>
            <button type="button" className="notif-head" onClick={() => void toggle(n)} aria-expanded={open === n.id}>
              <span className={`notif-dot ${n.readAt ? '' : 'on'}`} aria-hidden="true" />
              <span className="grow">
                <b>{n.title}</b>
                <span className="muted small"> · {fmt(n.createdAt)}{n.evidence ? ' · photo jointe' : ''}</span>
              </span>
              <Icon name={open === n.id ? 'x' : 'eye'} size={14} />
            </button>
            {open === n.id && <NotificationDetail n={n} />}
          </div>
        ))}
      </div>
    </section>
  )
}

function NotificationDetail({ n }: { n: DriverNotification }) {
  const [photo, setPhoto] = useState<Evidence | null>(null)
  const [photoError, setPhotoError] = useState<string | null>(null)
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null)
  const [explaining, setExplaining] = useState(false)
  const [explainError, setExplainError] = useState<string | null>(null)

  useEffect(() => {
    if (!n.evidence) return
    let url: string | null = null
    let cancelled = false
    api.notificationEvidence(n.id)
      .then((e) => {
        url = e.url
        if (cancelled) URL.revokeObjectURL(e.url)
        else setPhoto(e)
      })
      .catch((err: unknown) => { if (!cancelled) setPhotoError(errorText(err, 'Photo')) })
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [n.id, n.evidence])

  async function explain() {
    setExplaining(true)
    setExplainError(null)
    try {
      setExplanation(await api.explainNotification(n.id))
    } catch (err) {
      setExplainError(errorText(err, 'Assistant'))
    } finally {
      setExplaining(false)
    }
  }

  return (
    <div className="notif-body stack" style={{ gap: 10 }}>
      <div>{n.message}</div>
      {n.plate && <div className="muted small">Plaque {n.plate}{n.slot ? ` · place ${n.slot}` : ''}</div>}
      {n.evidence && (
        photo ? (
          <figure className="evidence">
            <img src={photo.url} alt={`Photo de preuve : ${n.title}`} />
            <figcaption className="muted small">
              Prise le {photo.capturedAt ? fmt(photo.capturedAt) : '—'}
              {photo.sha256 && <> · empreinte <span className="mono" title={photo.sha256}>{photo.sha256.slice(0, 12)}…</span></>}
            </figcaption>
          </figure>
        ) : photoError ? <div className="msg error"><Icon name="alert" /> {photoError}</div>
          : <div className="skeleton" style={{ height: 120 }} />
      )}
      {!explanation && (
        <button type="button" className="secondary small" onClick={() => void explain()} disabled={explaining}>
          <Icon name="info" size={14} /> {explaining ? 'Explication en cours…' : 'Expliquer (assistant IA)'}
        </button>
      )}
      {explainError && <div className="msg error"><Icon name="alert" /> {explainError}</div>}
      {explanation && (
        <div className="explain stack" style={{ gap: 6 }}>
          <div>{explanation.explanation}</div>
          <b className="small">Que faire ?</b>
          <ul>{explanation.actions.map((a) => <li key={a}>{a}</li>)}</ul>
          <div className="muted small">
            {explanation.mode === 'generated' ? 'Rédigé par IA à partir du règlement' : 'Explication calculée par le système'}
            {explanation.sources.length > 0 && ` · ${explanation.sources.join(', ')}`}
          </div>
        </div>
      )}
    </div>
  )
}
