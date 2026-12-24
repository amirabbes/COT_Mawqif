import { useEffect, useState } from 'react'
import { VISION_TOKEN, VISION_URL } from '../api/client'
import { fmtDateTime, fromNow } from '../format'
import { Icon } from './Icon'

interface VisionHealth {
  ips: number
  camera?: string
  dernier: { event: 'vehicle_entered' | 'vehicle_exited'; plate: string; confidence?: number; ts: string } | null
}

const query = VISION_TOKEN ? `?token=${encodeURIComponent(VISION_TOKEN)}` : ''

/**
 * Flux vidéo annoté de la caméra d'entrée (service vision de la passerelle) : plaques encadrées, lecture en cours,
 * dernier passage reconnu. Le flux vient directement de la passerelle (MJPEG), pas du backend.
 */
export function CameraFeed() {
  const [health, setHealth] = useState<VisionHealth | null>(null)
  const [down, setDown] = useState(false)
  const [visible, setVisible] = useState(true)

  useEffect(() => {
    let cancelled = false
    const poll = () =>
      fetch(`${VISION_URL}/health${query}`, { cache: 'no-store' })
        .then((r) => (r.ok ? r.json() as Promise<VisionHealth> : Promise.reject(new Error(String(r.status)))))
        .then((h) => { if (!cancelled) { setHealth(h); setDown(false) } })
        .catch(() => { if (!cancelled) setDown(true) })
    void poll()
    const timer = setInterval(poll, 3000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  const last = health?.dernier

  return (
    <section className="panel">
      <div className="panel-head">
        <h2><Icon name="camera" /> Caméra d'entrée</h2>
        {!down && health && <span className="badge ok">{health.ips.toFixed(1)} img/s</span>}
        {down && <span className="badge bad">hors ligne</span>}
        {!down && (
          <button className="ghost small" onClick={() => setVisible((v) => !v)} style={{ marginLeft: 'auto' }}>
            <Icon name="eye" size={14} /> {visible ? 'Masquer' : 'Afficher'}
          </button>
        )}
      </div>
      {down ? (
        <div className="empty">
          <div className="empty-icon"><Icon name="camera" size={22} /></div>
          Flux indisponible : le service vision de la passerelle ne répond pas
          (docker compose --profile gateway --profile vision up -d vision).
        </div>
      ) : (
        <>
          {visible && health && (
            <img src={`${VISION_URL}/stream.mjpg${query}`} alt="Flux annoté de la caméra d'entrée"
              style={{ width: '100%', maxHeight: 420, objectFit: 'contain', background: '#111', borderRadius: 8 }} />
          )}
          <div className="muted small">
            {last ? (
              <>
                Dernière plaque reconnue : <span className="mono">{last.plate}</span>
                {' · '}{last.event === 'vehicle_entered' ? 'entrée' : 'sortie'}
                {last.confidence !== undefined && ` · confiance ${Math.round(last.confidence * 100)} %`}
                {' · '}<span title={fmtDateTime(last.ts)}>{fromNow(last.ts)}</span>
                {' · '}la décision est dans le journal ci-dessous.
              </>
            ) : 'Aucune plaque reconnue pour l\'instant.'}
          </div>
        </>
      )}
    </section>
  )
}
