import { useState } from 'react'
import { api } from '../api/client'
import type { AlertType } from '../api/types'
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
              <div key={a.id} className="list-item fade-in">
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
                </div>
                {isOpen && (
                  <button className="secondary small" disabled={busy === a.id} onClick={() => void acknowledge(a.id)}>
                    <Icon name="check" size={14} /> Acquitter
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </section>
    </>
  )
}
