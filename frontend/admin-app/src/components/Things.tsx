import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { ThingDescription, ThingType } from '../api/types'
import { fmtDateTime, fromNow } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { Icon } from './Icon'
import type { IconName } from './Icon'

const TYPE: Record<ThingType, { label: string; icon: IconName }> = {
  camera: { label: 'Caméra (plaques)', icon: 'camera' },
  distance_sensor: { label: 'Capteur de présence', icon: 'radar' },
  barrier: { label: 'Barrière', icon: 'gate' },
  gateway: { label: 'Passerelle', icon: 'router' },
}

export function Things({ data }: { data: AdminData }) {
  const nameOf = (id: string | null) => (id ? data.parkings.find((p) => p.id === id)?.name ?? id : 'Non rattaché')
  const online = data.things.filter((t) => t.state === 'online').length
  const [open, setOpen] = useState<string | null>(null)
  const sorted = [...data.things].sort((a, b) => Number(a.state === 'online') - Number(b.state === 'online') || a.id.localeCompare(b.id))

  return (
    <>
      <div className="page-title">
        <h1>Objets connectés</h1>
        <span className={`badge ${online === data.things.length ? 'ok' : 'bad'}`}>{online} / {data.things.length} en ligne</span>
      </div>

      {data.things.length === 0 ? (
        <div className="panel empty">
          <div className="empty-icon"><Icon name="cpu" size={22} /></div>
          Aucun objet. Lancez le simulateur : il publie les états en MQTT.
        </div>
      ) : (
        <div className="grid">
          {sorted.map((t) => {
            const type = TYPE[t.type]
            const up = t.state === 'online'
            return (
              <article key={t.id} className="card fade-in">
                <div className="row">
                  <div className={`leading-icon ${up ? 'ok' : 'bad'}`}><Icon name={type.icon} /></div>
                  <div className="grow" style={{ minWidth: 0 }}>
                    <div className="title" style={{ fontWeight: 600 }}>{type.label}</div>
                    <div className="mono small muted" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{t.id}</div>
                  </div>
                  <span className={`badge ${up ? 'ok' : 'bad'}`}>{up ? 'En ligne' : 'Hors ligne'}</span>
                </div>
                <div className="meta">
                  <span><Icon name="pin" size={14} /> {nameOf(t.parkingId)}</span>
                  <span title={t.lastSeen ? fmtDateTime(t.lastSeen) : undefined}><Icon name="clock" size={14} /> {fromNow(t.lastSeen)}</span>
                </div>
                {t.lastDatum && <div className="mono small muted" style={{ wordBreak: 'break-all' }}>Dernière donnée : {t.lastDatum}</div>}
                <div>
                  <button className="ghost small" onClick={() => setOpen(open === t.id ? null : t.id)} aria-expanded={open === t.id}>
                    <Icon name="info" size={14} /> {open === t.id ? 'Fermer' : 'Thing Description'}
                  </button>
                </div>
                {open === t.id && <TdPanel thingId={t.id} />}
              </article>
            )
          })}
        </div>
      )}
    </>
  )
}

const SECTIONS = [
  { key: 'properties', label: 'Propriétés' },
  { key: 'actions', label: 'Actions' },
  { key: 'events', label: 'Événements' },
] as const

/** Web of Things : Thing Description W3C (GET /things/{id}/td), résumée puis en JSON. */
function TdPanel({ thingId }: { thingId: string }) {
  const [td, setTd] = useState<ThingDescription | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    api.thingDescription(thingId)
      .then((d) => { if (!cancelled) setTd(d) })
      .catch((e: unknown) => { if (!cancelled) setError(e instanceof Error ? e.message : String(e)) })
    return () => { cancelled = true }
  }, [thingId])

  const download = () => {
    if (!td) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(td, null, 2)], { type: 'application/td+json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `${thingId}.td.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (error) return <div className="small" style={{ color: 'var(--bad)' }}>{error}</div>
  if (!td) return <div className="small muted">Chargement de la Thing Description…</div>

  return (
    <div className="fade-in" style={{ display: 'grid', gap: 8 }}>
      <div className="mono small muted">{td.id}</div>
      {SECTIONS.map(({ key, label }) => {
        const entries = Object.entries(td[key] ?? {})
        if (entries.length === 0) return null
        return (
          <div key={key} className="small">
            <strong>{label}</strong>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {entries.map(([name, a]) => (
                <li key={name}><span className="mono">{name}</span>{(a.title ?? a.description) && <span className="muted"> — {a.title ?? a.description}</span>}</li>
              ))}
            </ul>
          </div>
        )
      })}
      <details>
        <summary className="small" style={{ cursor: 'pointer' }}>JSON-LD complet</summary>
        <pre className="mono small" style={{ maxHeight: 280, overflow: 'auto', background: 'var(--surface-2)', padding: 10, borderRadius: 8, margin: '6px 0 0' }}>
          {JSON.stringify(td, null, 2)}
        </pre>
      </details>
      <div>
        <button className="secondary small" onClick={download}><Icon name="arrow" size={14} /> Télécharger (.td.json)</button>
      </div>
    </div>
  )
}
