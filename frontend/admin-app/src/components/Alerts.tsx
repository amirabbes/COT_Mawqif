import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Alert, AlertType, Evidence, ExplainResponse } from '../api/types'
import { errorText, fmtDateTime, fromNow } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { Icon } from './Icon'
import type { IconName } from './Icon'

const TYPE: Record<AlertType, { label: string; icon: IconName; tone: 'warn' | 'bad' }> = {
  parking_full: { label: 'Parking complet', icon: 'car', tone: 'warn' },
  wrong_parking: { label: 'Mauvais stationnement', icon: 'pin', tone: 'warn' },
  plate_refused: { label: 'Plaque refusée', icon: 'camera', tone: 'bad' },
  thing_offline: { label: 'Objet hors ligne', icon: 'cpu', tone: 'bad' },
  unauthorized_access: { label: 'Accès non autorisé', icon: 'shield', tone: 'bad' },
}

type Filter = 'open' | 'acknowledged' | 'all'

export function Alerts({ data }: { data: AdminData }) {
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('open')
  const [busy, setBusy] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<string | null>(null)
  const nameOf = (id: string) => data.parkings.find((p) => p.id === id)?.name ?? id

  async function acknowledge(id: string) {
    setError(null)
    setBusy(id)
    try {
      data.setAlert(await api.acknowledgeAlert(id))
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(null)
    }
  }

  const openCount = data.alerts.filter((a) => a.status === 'open').length
  const shown = [...data.alerts]
    .filter((a) => filter === 'all' || a.status === filter)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))

  return (
    <>
      <div className="page-title">
        <h1>Alertes</h1>
        <div className="segmented">
          <button className={filter === 'open' ? 'active' : ''} onClick={() => setFilter('open')}>Ouvertes ({openCount})</button>
          <button className={filter === 'acknowledged' ? 'active' : ''} onClick={() => setFilter('acknowledged')}>Acquittées</button>
          <button className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>Toutes</button>
        </div>
      </div>

      <section className="panel">
        {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
        {shown.length === 0 && (
          <div className="empty">
            <div className="empty-icon"><Icon name={filter === 'open' ? 'check' : 'bell'} size={22} /></div>
            {filter === 'open' ? 'Aucune alerte ouverte. Tout est en ordre.' : 'Aucune alerte. Lancez le simulateur pour en générer.'}
          </div>
        )}
        <div className="list">
          {shown.map((a) => {
            const t = TYPE[a.type]
            const isOpen = a.status === 'open'
            return (
              <div key={a.id} className="list-item alert-item fade-in">
                <div className={`leading-icon ${isOpen ? t.tone : 'muted'}`}><Icon name={t.icon} /></div>
                <div className="grow">
                  <div className="row" style={{ gap: 8 }}>
                    <span className="title">{t.label}</span>
                    <span className={`badge ${isOpen ? t.tone : 'ok'}`}>{isOpen ? 'Ouverte' : 'Acquittée'}</span>
                  </div>
                  <div className="muted small">
                    {nameOf(a.parkingId)}
                    {a.slot !== null && ` · place ${a.slot}`}
                    {a.plate && <> · <span className="mono">{a.plate}</span></>}
                    {' · '}<span title={fmtDateTime(a.createdAt)}>{fromNow(a.createdAt)}</span>
                  </div>
                  {a.message && <div className="small" style={{ marginTop: 4 }}>{a.message}</div>}
                  {expanded === a.id && <AlertDetail alert={a} />}
                </div>
                <div className="alert-actions">
                  <button className="ghost small" onClick={() => setExpanded(expanded === a.id ? null : a.id)} aria-expanded={expanded === a.id}>
                    <Icon name={a.evidenceSha256 ? 'camera' : 'info'} size={14} /> {expanded === a.id ? 'Fermer' : a.evidenceSha256 ? 'Preuve et explication' : 'Expliquer'}
                  </button>
                  {isOpen && (
                    <button className="secondary small" disabled={busy === a.id} onClick={() => void acknowledge(a.id)}>
                      <Icon name="check" size={14} /> Acquitter
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </section>
    </>
  )
}

/** Photo de preuve horodatée (si jointe) et explication de l'alerte par l'agent IA, à la demande. */
function AlertDetail({ alert }: { alert: Alert }) {
  const [photo, setPhoto] = useState<Evidence | null>(null)
  const [photoError, setPhotoError] = useState<string | null>(null)
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null)
  const [explaining, setExplaining] = useState(false)
  const [explainError, setExplainError] = useState<string | null>(null)

  useEffect(() => {
    if (!alert.evidenceSha256) return
    let url: string | null = null
    let cancelled = false
    api.alertEvidence(alert.id)
      .then((e) => {
        url = e.url
        if (cancelled) URL.revokeObjectURL(e.url)
        else setPhoto(e)
      })
      .catch((err: unknown) => { if (!cancelled) setPhotoError(errorText(err)) })
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [alert.id, alert.evidenceSha256])

  async function explain() {
    setExplaining(true)
    setExplainError(null)
    try {
      setExplanation(await api.explainAlert(alert.id))
    } catch (err) {
      setExplainError(errorText(err))
    } finally {
      setExplaining(false)
    }
  }

  const sha = photo?.sha256 ?? alert.evidenceSha256
  const integrity = photo?.sha256 && alert.evidenceSha256 ? photo.sha256 === alert.evidenceSha256 : null

  return (
    <div className="alert-detail">
      {alert.evidenceSha256 && (
        <figure className="evidence">
          {photo ? <img src={photo.url} alt="Photo de preuve horodatée" />
            : photoError ? <div className="msg error"><Icon name="alert" /> {photoError}</div>
            : <div className="skeleton" style={{ height: 140 }} />}
          <figcaption className="muted small">
            Prise le {alert.evidenceCapturedAt ? fmtDateTime(alert.evidenceCapturedAt) : '—'}
            {sha && <> · SHA-256 <span className="mono" title={sha}>{sha.slice(0, 16)}…</span></>}
            {integrity === true && <span className="badge ok" style={{ marginLeft: 6 }}>empreinte vérifiée</span>}
            {integrity === false && <span className="badge bad" style={{ marginLeft: 6 }}>empreinte différente</span>}
          </figcaption>
        </figure>
      )}
      {!explanation && (
        <button className="secondary small" onClick={() => void explain()} disabled={explaining}>
          <Icon name="info" size={14} /> {explaining ? 'Explication en cours…' : 'Expliquer (assistant IA)'}
        </button>
      )}
      {explainError && <div className="msg error"><Icon name="alert" /> {explainError}</div>}
      {explanation && (
        <div className="explain">
          <div>{explanation.explanation}</div>
          <b className="small">À faire</b>
          <ul>{explanation.actions.map((x) => <li key={x}>{x}</li>)}</ul>
          <div className="muted small">
            {explanation.mode === 'generated'
              ? `Rédigé par IA (prompt v${explanation.promptVersion ?? '?'}) à partir du règlement`
              : 'Explication calculée par le système'}
            {explanation.sources.length > 0 && ` · ${explanation.sources.join(', ')}`}
            {' · '}l'agent n'effectue aucune action
          </div>
        </div>
      )}
    </div>
  )
}
