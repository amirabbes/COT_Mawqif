import { useState } from 'react'
import { useSlots } from '../hooks/useSlots'
import type { Parking, Slot } from '../api/types'
import { Icon } from './Icon'
import { ParkingLot } from './ParkingLot'

interface Props {
  parking: Parking
  /** Places reçues en direct (plus récentes que la liste chargée en REST). */
  slotEvents: Record<string, Slot>
  selected: boolean
  onReserve: () => void
}

const BARRIER_LABEL = { open: 'Barrière ouverte', closed: 'Barrière fermée', unknown: 'Barrière : état inconnu' } as const

/** Niveau de disponibilité : vert, orange (moins de 20 % de places libres) ou rouge (complet). */
function level(free: number, total: number): 'ok' | 'warn' | 'bad' {
  if (free <= 0) return 'bad'
  return total > 0 && free / total < 0.2 ? 'warn' : 'ok'
}

export function ParkingCard({ parking, slotEvents, selected, onReserve }: Props) {
  const [expanded, setExpanded] = useState(false)
  const { slots, loading, error } = useSlots(parking.id, slotEvents, expanded)

  const lvl = level(parking.freeSlots, parking.totalSlots)
  const occupied = parking.totalSlots > 0 ? ((parking.totalSlots - parking.freeSlots) / parking.totalSlots) * 100 : 0
  const statusText = lvl === 'bad' ? 'Complet' : lvl === 'warn' ? 'Presque complet' : 'Disponible'
  // lat/lon peuvent être absents de la réponse (champ omis) : on teste null ET undefined.
  const route = parking.lat != null && parking.lon != null
    ? `https://www.google.com/maps/dir/?api=1&destination=${parking.lat},${parking.lon}`
    : null

  return (
    <article className={`card interactive fade-in${selected ? ' selected' : ''}`}>
      <div className="row between">
        <h3 className="grow">{parking.name}</h3>
        <span className={`badge ${lvl}`}>{statusText}</span>
      </div>

      <div className="stack" style={{ gap: 8 }}>
        <div className={`availability ${lvl}`}>
          <b>{parking.freeSlots}</b>
          <span className="muted">/ {parking.totalSlots} places libres</span>
        </div>
        <div className={`meter ${lvl}`} role="progressbar" aria-valuenow={Math.round(occupied)} aria-valuemin={0} aria-valuemax={100} aria-label="Occupation">
          <span style={{ width: `${occupied}%` }} />
        </div>
      </div>

      <div className="meta">
        <span><Icon name={parking.barrierState === 'open' ? 'unlock' : 'lock'} size={14} /> {BARRIER_LABEL[parking.barrierState]}</span>
        {parking.updatedAt && (
          <span><Icon name="clock" size={14} /> {new Date(parking.updatedAt).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}</span>
        )}
        {route && <a href={route} target="_blank" rel="noreferrer"><Icon name="pin" size={14} /> Itinéraire</a>}
      </div>

      <div className="row">
        <button className="grow" onClick={onReserve} disabled={lvl === 'bad'}>
          <Icon name="calendar" size={16} /> Réserver ici
        </button>
        <button className="secondary" onClick={() => setExpanded(!expanded)} aria-expanded={expanded}>
          <Icon name="eye" size={16} /> {expanded ? 'Masquer' : 'Voir le plan'}
        </button>
      </div>

      {expanded && (
        <div className="stack fade-in">
          {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
          {loading && <div className="muted">Chargement du plan…</div>}
          {!loading && !error && (
            <>
              <ParkingLot slots={slots} barrier={parking.barrierState} compact />
              <div className="legend">
                <span><i className="l-free" /> Libre</span>
                <span><i className="l-occupied" /> Occupée</span>
                <span><i className="l-reserved" /> Réservée</span>
              </div>
            </>
          )}
        </div>
      )}
    </article>
  )
}
