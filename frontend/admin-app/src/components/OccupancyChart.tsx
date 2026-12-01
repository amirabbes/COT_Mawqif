import { useEffect, useRef, useState } from 'react'
import type { OccupancyPoint } from '../hooks/useAdminData'
import { Icon } from './Icon'

/** Courbe du taux d'occupation global depuis l'ouverture de la console (aire + dernier point annoté). */
export function OccupancyChart({ points }: { points: OccupancyPoint[] }) {
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 300, h: 150 })

  useEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const last = points[points.length - 1]
  const { w, h } = size
  const pad = { l: 34, r: 12, t: 12, b: 20 }
  const iw = Math.max(1, w - pad.l - pad.r)
  const ih = Math.max(1, h - pad.t - pad.b)
  // Avec un seul point, on trace une ligne plate sur toute la largeur.
  const series = points.length === 1 ? [points[0], { ...points[0], t: points[0].t + 1 }] : points
  const t0 = series[0]?.t ?? 0
  const t1 = series[series.length - 1]?.t ?? 1
  const x = (t: number) => pad.l + ((t - t0) / Math.max(1, t1 - t0)) * iw
  const y = (r: number) => pad.t + (1 - r) * ih
  // Courbe en escalier : l'occupation reste constante jusqu'au changement suivant.
  const line = series.map((p, i) => (i === 0 ? `M${x(p.t)},${y(p.rate)}` : `H${x(p.t)}V${y(p.rate)}`)).join('')
  const area = series.length ? `${line}H${x(t1)}V${y(0)}H${x(t0)}Z` : ''

  return (
    <section className="panel">
      <div className="panel-head">
        <h2><Icon name="activity" /> Occupation</h2>
        {last && <span className="count">{Math.round(last.rate * 100)} % maintenant</span>}
      </div>
      <div className="spark" ref={box}>
        {series.length > 0 && (
          <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`Taux d'occupation depuis l'ouverture de la console, actuellement ${last ? Math.round(last.rate * 100) : 0} %`}>
            {[0, 0.5, 1].map((r) => (
              <g key={r}>
                <line x1={pad.l} x2={w - pad.r} y1={y(r)} y2={y(r)} stroke="var(--line)" strokeDasharray={r === 0 ? undefined : '3 4'} />
                <text x={pad.l - 6} y={y(r) + 4} textAnchor="end" fontSize="11" fill="var(--muted)">{r * 100}%</text>
              </g>
            ))}
            <path d={area} fill="var(--brand)" opacity="0.14" />
            <path d={line} fill="none" stroke="var(--brand)" strokeWidth="2.2" strokeLinejoin="round" />
            {last && <circle cx={x(t1)} cy={y(last.rate)} r="4.5" fill="var(--brand)" stroke="var(--surface)" strokeWidth="2" />}
            <text x={pad.l} y={h - 4} fontSize="11" fill="var(--muted)">
              {new Date(t0).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
            </text>
            <text x={w - pad.r} y={h - 4} fontSize="11" fill="var(--muted)" textAnchor="end">
              {new Date(t1).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
            </text>
          </svg>
        )}
      </div>
      <div className="muted small">Relevé à chaque changement de place depuis l'ouverture de la console.</div>
    </section>
  )
}
