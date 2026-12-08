import { useEffect, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import type { Forecast, ForecastMethod, OccupancyPoint } from '../api/types'

const METHOD_LABEL: Record<ForecastMethod, string> = {
  observed: 'observé',
  same_hour_last_weeks: 'prévu : même heure les semaines précédentes',
  same_hour_last_days: 'prévu : même heure les jours précédents',
  current: 'prévu : occupation actuelle reconduite',
}

const hourLabel = (iso: string) => new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
const pct = (rate: number) => `${Math.round(rate * 100)} %`

/**
 * Occupation horaire des dernières 24 h (trait plein) et prévision des prochaines heures (pointillés).
 * Une seule série : pas de légende, la prévision est nommée directement sur le graphique.
 */
export function ForecastChart({ data }: { data: Forecast }) {
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 320, h: 170 })
  const [hover, setHover] = useState<number | null>(null)

  useEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const points: OccupancyPoint[] = [...data.history, ...data.forecast]
  if (points.length === 0) return <div className="muted small">Pas encore de passages enregistrés.</div>

  const { w, h } = size
  const pad = { l: 36, r: 14, t: 14, b: 22 }
  const iw = Math.max(1, w - pad.l - pad.r)
  const ih = Math.max(1, h - pad.t - pad.b)
  const times = points.map((p) => new Date(p.t).getTime())
  const t0 = times[0]
  const t1 = Math.max(times[times.length - 1], t0 + 1)
  const x = (t: number) => pad.l + ((t - t0) / (t1 - t0)) * iw
  const y = (r: number) => pad.t + (1 - r) * ih
  const path = (list: { t: number; r: number }[]) => list.map((p, i) => `${i ? 'L' : 'M'}${x(p.t)},${y(p.r)}`).join('')

  const observed = data.history.map((p) => ({ t: new Date(p.t).getTime(), r: p.rate }))
  // La prévision part du dernier point observé pour que les deux tracés se rejoignent.
  const predicted = [...observed.slice(-1), ...data.forecast.map((p) => ({ t: new Date(p.t).getTime(), r: p.rate }))]
  const split = observed.length ? observed[observed.length - 1].t : null
  const last = data.forecast[data.forecast.length - 1]

  function onMove(e: PointerEvent<SVGRectElement>) {
    const rect = e.currentTarget.getBoundingClientRect()
    const px = ((e.clientX - rect.left) / rect.width) * iw + pad.l
    let best = 0
    times.forEach((t, i) => { if (Math.abs(x(t) - px) < Math.abs(x(times[best]) - px)) best = i })
    setHover(best)
  }

  const hp = hover !== null ? points[hover] : null
  const hx = hover !== null ? x(times[hover]) : 0

  return (
    <div className="stack" style={{ gap: 8 }}>
      <div className="spark forecast" ref={box} style={{ position: 'relative' }}>
        <svg viewBox={`0 0 ${w} ${h}`} role="img"
          aria-label={`Occupation des dernières 24 heures et prévision : ${last ? `${pct(last.rate)} attendus à ${hourLabel(last.t)}` : 'pas de prévision'}`}>
          {[0, 0.5, 1].map((r) => (
            <g key={r}>
              <line x1={pad.l} x2={w - pad.r} y1={y(r)} y2={y(r)} stroke="var(--line)" strokeDasharray={r === 0 ? undefined : '3 4'} />
              <text x={pad.l - 6} y={y(r) + 4} textAnchor="end" fontSize="11" fill="var(--muted)">{r * 100}%</text>
            </g>
          ))}
          {split !== null && data.forecast.length > 0 && (
            <g>
              <rect x={x(split)} y={pad.t} width={Math.max(0, w - pad.r - x(split))} height={ih} fill="var(--brand)" opacity="0.06" />
              <text x={w - pad.r - 4} y={pad.t + 12} textAnchor="end" fontSize="11" fill="var(--muted)">Prévision</text>
            </g>
          )}
          {observed.length > 0 && <path d={path(observed)} fill="none" stroke="var(--brand)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />}
          {predicted.length > 1 && <path d={path(predicted)} fill="none" stroke="var(--brand)" strokeWidth="2" strokeDasharray="5 5" strokeLinecap="round" />}
          {last && (
            <circle cx={x(new Date(last.t).getTime())} cy={y(last.rate)} r="4.5" fill="var(--surface)" stroke="var(--brand)" strokeWidth="2" />
          )}
          {hp && (
            <g pointerEvents="none">
              <line x1={hx} x2={hx} y1={pad.t} y2={pad.t + ih} stroke="var(--muted)" strokeDasharray="2 3" />
              <circle cx={hx} cy={y(hp.rate)} r="4.5" fill="var(--brand)" stroke="var(--surface)" strokeWidth="2" />
            </g>
          )}
          <text x={pad.l} y={h - 5} fontSize="11" fill="var(--muted)">{hourLabel(points[0].t)}</text>
          <text x={w - pad.r} y={h - 5} fontSize="11" fill="var(--muted)" textAnchor="end">{hourLabel(points[points.length - 1].t)}</text>
          <rect x={pad.l} y={0} width={iw} height={h} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
        </svg>
        {hp && (
          <div className="chart-tip" style={{ left: Math.min(Math.max(hx, 70), w - 70), top: 0 }}>
            <b>{hourLabel(hp.t)} · {pct(hp.rate)}</b>
            <span>{METHOD_LABEL[hp.method]}{hp.samples > 0 ? ` (${hp.samples} relevé${hp.samples > 1 ? 's' : ''})` : ''}</span>
          </div>
        )}
      </div>
      <details className="small">
        <summary className="muted">Voir les valeurs</summary>
        <div className="tablewrap">
          <table>
            <thead><tr><th>Heure</th><th>Occupation</th><th>Source</th></tr></thead>
            <tbody>
              {points.map((p) => (
                <tr key={p.t}><td>{hourLabel(p.t)}</td><td>{pct(p.rate)}</td><td>{METHOD_LABEL[p.method]}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
