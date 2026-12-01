import type { ThingType } from '../api/types'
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
              </article>
            )
          })}
        </div>
      )}
    </>
  )
}
