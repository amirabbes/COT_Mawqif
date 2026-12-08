import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AlertType, Forecast, Stats } from '../api/types'
import { errorText } from '../format'
import type { AdminData } from '../hooks/useAdminData'
import { ForecastChart } from './ForecastChart'
import { Icon } from './Icon'
import type { IconName } from './Icon'

const PERIODS = [
  { hours: 24, label: '24 h' },
  { hours: 24 * 7, label: '7 jours' },
  { hours: 24 * 30, label: '30 jours' },
] as const

const INCIDENT_LABEL: Record<AlertType, string> = {
  parking_full: 'parking complet',
  wrong_parking: 'mauvais stationnement',
  plate_refused: 'plaque refusée',
  thing_offline: 'objet hors ligne',
  unauthorized_access: 'accès non autorisé',
}

function duration(seconds: number | null): string {
  if (seconds === null) return '—'
  if (seconds < 60) return `${seconds} s`
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min`
  return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`
}

const money = (tnd: number) => `${tnd.toLocaleString('fr-FR', { minimumFractionDigits: 3, maximumFractionDigits: 3 })} TND`

function Tile({ icon, value, label, sub }: { icon: IconName; value: string; label: string; sub?: string }) {
  return (
    <div className="card kpi">
      <div className="leading-icon"><Icon name={icon} /></div>
      <div>
        <b>{value}</b>
        <span>{label}</span>
        {sub && <span className="small" style={{ display: 'block' }}>{sub}</span>}
      </div>
    </div>
  )
}

/** KPI de l'exploitant (durée moyenne, rotation, incidents, recettes) et prévision d'occupation, calculés par le backend. */
export function Insights({ data }: { data: AdminData }) {
  const [parkingId, setParkingId] = useState<string | null>(null)
  const [hours, setHours] = useState<number>(24)
  const [stats, setStats] = useState<Stats | null>(null)
  const [forecast, setForecast] = useState<Forecast | null>(null)
  const [error, setError] = useState<string | null>(null)
  const selected = parkingId ?? data.parkings[0]?.id ?? null
  // Dernier passage ou dernière alerte reçus : les chiffres sont recalculés juste après.
  const trigger = data.log.find((m) => m.type === 'visit_updated' || m.type === 'alert_created')?.ts

  useEffect(() => {
    if (!selected) return
    let cancelled = false
    const load = () => {
      Promise.all([api.getStats(selected, hours), api.getForecast(selected, 4)])
        .then(([s, f]) => {
          if (cancelled) return
          setStats(s)
          setForecast(f)
          setError(null)
        })
        .catch((e) => { if (!cancelled) setError(errorText(e)) })
    }
    const soon = setTimeout(load, trigger ? 800 : 0)
    const every = setInterval(load, 30_000)
    return () => {
      cancelled = true
      clearTimeout(soon)
      clearInterval(every)
    }
  }, [selected, hours, trigger])

  const incidents = stats
    ? (Object.entries(stats.incidents) as [AlertType, number][])
        .sort((a, b) => b[1] - a[1])
        .map(([type, n]) => `${n} ${INCIDENT_LABEL[type] ?? type}`)
        .join(' · ')
    : ''
  const next = forecast?.forecast[0]

  return (
    <section className="panel fade-in">
      <div className="panel-head">
        <h2><Icon name="activity" /> Indicateurs</h2>
        {data.parkings.length > 1 && (
          <select value={selected ?? ''} onChange={(e) => setParkingId(e.target.value)} aria-label="Parking">
            {data.parkings.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        )}
        <div className="segmented" role="group" aria-label="Période">
          {PERIODS.map((p) => (
            <button key={p.hours} className={hours === p.hours ? 'active' : ''} onClick={() => setHours(p.hours)}>{p.label}</button>
          ))}
        </div>
      </div>

      {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
      {!stats && !error && <div className="muted">Chargement…</div>}

      {stats && (
        <div className="kpis">
          <Tile icon="car" value={`${stats.entries}`} label="entrées"
            sub={`${stats.exits} sortie${stats.exits > 1 ? 's' : ''} · ${stats.refused} refus`} />
          <Tile icon="clock" value={duration(stats.averageStaySeconds)} label="durée moyenne" />
          <Tile icon="refresh" value={stats.rotation.toLocaleString('fr-FR')} label="rotation (voitures par place)" />
          <Tile icon="key" value={money(stats.revenue)} label="recettes" />
          <Tile icon="bell" value={`${stats.incidentsTotal}`} label={`incident${stats.incidentsTotal > 1 ? 's' : ''}`} sub={incidents || undefined} />
        </div>
      )}

      {forecast && (
        <div className="stack" style={{ gap: 6 }}>
          <div className="row" style={{ justifyContent: 'space-between', alignItems: 'baseline' }}>
            <strong>Occupation et prévision</strong>
            {next && (
              <span className="muted small">
                Dans une heure : <b style={{ color: 'var(--text)' }}>{Math.round(next.rate * 100)} %</b> prévus
              </span>
            )}
          </div>
          <ForecastChart data={forecast} />
          <div className="muted small">
            Moyenne de la même heure les semaines (ou jours) précédents, mêlée à l'occupation actuelle pour les heures proches.
          </div>
        </div>
      )}
    </section>
  )
}
