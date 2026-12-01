import type { BarrierState, Slot } from '../api/types'

/**
 * Plan du parking vu du dessus : deux rangées de places de part et d'autre d'une allée, barrière à l'entrée.
 * Une voiture est dessinée dans chaque place occupée (couleur tirée de la plaque), une place réservée porte un « R ».
 */
interface Props {
  slots: Slot[]
  barrier: BarrierState
  /** Afficher les plaques (vue exploitant uniquement). */
  showPlates?: boolean
  compact?: boolean
}

const CAR_COLORS = ['#e4572e', '#2e86de', '#f2c14e', '#7a5cfa', '#1b998b', '#e8e8e8', '#3d3d3d', '#c0392b']
const LABEL = { free: 'libre', occupied: 'occupée', reserved: 'réservée' } as const

function colorOf(plate: string | null): string {
  if (!plate) return CAR_COLORS[0]
  let h = 0
  for (const c of plate) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return CAR_COLORS[h % CAR_COLORS.length]
}

function Stall({ slot, showPlates }: { slot: Slot; showPlates: boolean }) {
  const title = `Place ${slot.number} : ${LABEL[slot.state]}${showPlates && slot.plate ? ` (${slot.plate})` : ''}`
  return (
    <div className={`stall ${slot.state}`} title={title} aria-label={title}>
      <span className="stall-num">{slot.number}</span>
      {slot.state === 'occupied' && (
        <div className="car" key={slot.plate ?? 'car'} style={{ ['--car' as string]: colorOf(slot.plate) }}>
          <i className="glass" />
          <i className="roof" />
        </div>
      )}
      {slot.state === 'reserved' && <span className="stall-r">R</span>}
      {showPlates && slot.plate && slot.state === 'occupied' && <span className="stall-plate">{slot.plate}</span>}
    </div>
  )
}

export function ParkingLot({ slots, barrier, showPlates = false, compact = false }: Props) {
  const sorted = [...slots].sort((a, b) => a.number - b.number)
  const half = Math.ceil(sorted.length / 2)
  const top = sorted.slice(0, half)
  const bottom = sorted.slice(half)
  const open = barrier === 'open'

  if (sorted.length === 0) {
    return <div className="lot lot-empty">Plan des places en cours de chargement…</div>
  }

  return (
    <div className={`lot${compact ? ' compact' : ''}`} role="group" aria-label="Plan du parking">
      <div className="lot-row" style={{ gridTemplateColumns: `repeat(${top.length}, minmax(0, 1fr))` }}>
        {top.map((s) => <Stall key={s.id} slot={s} showPlates={showPlates} />)}
      </div>
      <div className="aisle">
        <div className={`gate ${barrier}`} title={open ? 'Barrière ouverte' : barrier === 'closed' ? 'Barrière fermée' : 'État de la barrière inconnu'}>
          <span className="gate-post" />
          <span className="gate-arm" />
        </div>
        <span className="aisle-text">Entrée</span>
        <span className="aisle-dash" />
      </div>
      <div className="lot-row bottom" style={{ gridTemplateColumns: `repeat(${Math.max(bottom.length, 1)}, minmax(0, 1fr))` }}>
        {bottom.map((s) => <Stall key={s.id} slot={s} showPlates={showPlates} />)}
      </div>
    </div>
  )
}
