import { useEffect, useMemo, useState } from 'react'
import { logout } from './api/client'
import { AuthPanel } from './components/AuthPanel'
import { Icon } from './components/Icon'
import { ParkingCard } from './components/ParkingCard'
import { ParkingLot } from './components/ParkingLot'
import { Toasts } from './components/Toasts'
import { ReservationForm } from './components/ReservationForm'
import { useParkings } from './hooks/useParkings'
import { useSession } from './hooks/useSession'
import { useSlots } from './hooks/useSlots'

const LIVE_LABEL = { open: 'Temps réel', connecting: 'Connexion…', closed: 'Hors ligne' } as const

type Filter = 'all' | 'available'

export default function App() {
  const { parkings, slotEvents, loading, error, live } = useParkings()
  const { session, me } = useSession()
  const loggedIn = session !== null
  const [selected, setSelected] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [online, setOnline] = useState(() => navigator.onLine)

  useEffect(() => {
    const up = () => setOnline(true)
    const down = () => setOnline(false)
    window.addEventListener('online', up)
    window.addEventListener('offline', down)
    return () => {
      window.removeEventListener('online', up)
      window.removeEventListener('offline', down)
    }
  }, [])

  // Plan en direct du bandeau : le parking choisi, sinon le premier.
  const featured = parkings.find((p) => p.id === selected) ?? parkings[0] ?? null
  const featuredSlots = useSlots(featured?.id ?? null, slotEvents)

  const totals = useMemo(() => {
    const free = parkings.reduce((n, p) => n + p.freeSlots, 0)
    const total = parkings.reduce((n, p) => n + p.totalSlots, 0)
    return { free, total, open: parkings.filter((p) => p.freeSlots > 0).length }
  }, [parkings])

  const visible = parkings
    .filter((p) => filter === 'all' || p.freeSlots > 0)
    .filter((p) => p.name.toLowerCase().includes(search.trim().toLowerCase()))

  function reserveAt(parkingId: string) {
    setSelected(parkingId)
    document.getElementById('reserver')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <>
      <header className="app-header">
        <div className="brand">
          <div className="logo">P</div>
          <div>
            <div className="brand-name">Mawqif</div>
            <div className="brand-sub">Stationnement intelligent</div>
          </div>
        </div>
        <div className="header-actions">
          <span className={`live-pill ${live}`} title="Mises à jour des places en direct">
            <span className="pulse" />
            {LIVE_LABEL[live]}
          </span>
          {loggedIn ? (
            <span className="user-chip">
              <span className="avatar">{me?.username.slice(0, 1) ?? '·'}</span>
              <span className="who">{me?.username ?? '…'}</span>
              <button className="icon-btn" onClick={logout} title="Se déconnecter" aria-label="Se déconnecter">
                <Icon name="logout" size={16} />
              </button>
            </span>
          ) : (
            <button className="secondary small" onClick={() => document.getElementById('compte')?.scrollIntoView({ behavior: 'smooth' })}>
              <Icon name="user" size={16} /> Se connecter
            </button>
          )}
        </div>
      </header>

      {!online && <div className="offline-bar">Hors connexion : les informations affichées peuvent ne plus être à jour.</div>}
      <Toasts />

      <main className="page">
        <section className="hero hero-grid">
          <div className="stack" style={{ gap: 18 }}>
          <div className="stack">
            <h1>Trouvez une place en quelques secondes</h1>
            <p>Disponibilités mises à jour en direct par les capteurs du parking. Réservez votre place avant d'arriver, entrez sans ticket.</p>
          </div>
          <div className="hero-stats">
            <div className="hero-stat">
              <b>{loading ? '—' : totals.free}</b>
              <span>places libres maintenant</span>
            </div>
            <div className="hero-stat">
              <b>{loading ? '—' : `${totals.open}/${parkings.length}`}</b>
              <span>parkings disponibles</span>
            </div>
            <div className="hero-stat">
              <b>{loading || totals.total === 0 ? '—' : `${Math.round(((totals.total - totals.free) / totals.total) * 100)} %`}</b>
              <span>taux d'occupation</span>
            </div>
          </div>
          </div>
          {featured && (
            <div className="hero-lot">
              <div className="hero-lot-head">
                <span>{featured.name} · en direct</span>
                <span>{featured.freeSlots} libre{featured.freeSlots > 1 ? 's' : ''}</span>
              </div>
              <ParkingLot slots={featuredSlots.slots} barrier={featured.barrierState} compact />
            </div>
          )}
        </section>

        <div className="layout">
          <section className="stack" aria-labelledby="parkings-title">
            <div className="row between">
              <div className="section-title">
                <h2 id="parkings-title">Parkings</h2>
                <span className="muted">{visible.length} affiché{visible.length > 1 ? 's' : ''}</span>
              </div>
              <div className="segmented" role="tablist">
                <button className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>Tous</button>
                <button className={filter === 'available' ? 'active' : ''} onClick={() => setFilter('available')}>Avec places</button>
              </div>
            </div>
            {parkings.length > 3 && (
              <input type="search" placeholder="Rechercher un parking…" value={search} onChange={(e) => setSearch(e.target.value)} />
            )}

            {error && (
              <div className="msg error"><Icon name="alert" /> {error}</div>
            )}
            {loading && (
              <div className="grid">
                <div className="skeleton" />
                <div className="skeleton" />
              </div>
            )}
            {!loading && !error && visible.length === 0 && (
              <div className="panel empty">
                <div className="empty-icon"><Icon name="car" size={22} /></div>
                {parkings.length === 0 ? 'Aucun parking pour le moment.' : 'Aucun parking ne correspond.'}
              </div>
            )}
            <div className="grid">
              {visible.map((p) => (
                <ParkingCard
                  key={p.id}
                  parking={p}
                  slotEvents={slotEvents}
                  selected={p.id === selected}
                  onReserve={() => reserveAt(p.id)}
                />
              ))}
            </div>
          </section>

          <aside className="sidebar">
            <AuthPanel me={me} loggedIn={loggedIn} />
            <ReservationForm parkings={parkings} loggedIn={loggedIn} parkingId={selected} onParkingChange={setSelected} />
          </aside>
        </div>
      </main>
    </>
  )
}
