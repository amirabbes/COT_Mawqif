import { useEffect, useMemo, useState } from 'react'
import { logout } from './api/client'
import { Assistant } from './components/Assistant'
import { AuthPanel } from './components/AuthPanel'
import { Icon } from './components/Icon'
import { Notifications } from './components/Notifications'
import { ParkingCard } from './components/ParkingCard'
import { ParkingLot } from './components/ParkingLot'
import { ParkingMap } from './components/ParkingMap'
import { Toasts } from './components/Toasts'
import { ReservationForm } from './components/ReservationForm'
import { useParkings } from './hooks/useParkings'
import { useSession } from './hooks/useSession'
import { useSlots } from './hooks/useSlots'
import { distance, fmtDistance, positionOf } from './geo'
import type { Position } from './geo'

const LIVE_LABEL = { open: 'Temps réel', connecting: 'Connexion…', closed: 'Hors ligne' } as const

type Filter = 'all' | 'available'

export default function App() {
  const { parkings, slotEvents, loading, error, live, notificationSignal } = useParkings()
  const { session, me } = useSession()
  const loggedIn = session !== null
  const [selected, setSelected] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [search, setSearch] = useState('')
  const [online, setOnline] = useState(() => navigator.onLine)
  const [here, setHere] = useState<Position | null>(null)
  const [locating, setLocating] = useState(false)
  const [geoError, setGeoError] = useState<string | null>(null)
  const [showMap, setShowMap] = useState(true)
  const [unread, setUnread] = useState(0)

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

  // Distance de chaque parking quand l'automobiliste a partagé sa position (null sinon).
  const distanceTo = (p: (typeof parkings)[number]) => {
    const pos = positionOf(p)
    return here && pos ? distance(here, pos) : null
  }
  const visible = parkings
    .filter((p) => filter === 'all' || p.freeSlots > 0)
    .filter((p) => p.name.toLowerCase().includes(search.trim().toLowerCase()))
    .map((p) => ({ parking: p, meters: distanceTo(p) }))
    .sort((a, b) => (a.meters ?? Infinity) - (b.meters ?? Infinity))

  function locate() {
    if (!('geolocation' in navigator)) {
      setGeoError("Ce navigateur ne donne pas accès à la position.")
      return
    }
    setLocating(true)
    setGeoError(null)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setHere({ lat: p.coords.latitude, lon: p.coords.longitude })
        setLocating(false)
        setShowMap(true)
      },
      (err) => {
        setGeoError(err.code === err.PERMISSION_DENIED
          ? 'Position refusée : autorisez la localisation pour ce site dans le navigateur.'
          : 'Position indisponible pour le moment.')
        setLocating(false)
      },
      { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 },
    )
  }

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
            <>
            <button className="icon-btn bell" title="Notifications" aria-label={`Notifications${unread ? ` (${unread} non lues)` : ''}`}
              onClick={() => document.getElementById('notifications')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>
              <Icon name="bell" size={18} />
              {unread > 0 && <span className="bell-count">{unread > 9 ? '9+' : unread}</span>}
            </button>
            <span className="user-chip">
              <span className="avatar">{me?.username.slice(0, 1) ?? '·'}</span>
              <span className="who">{me?.username ?? '…'}</span>
              <button className="icon-btn" onClick={logout} title="Se déconnecter" aria-label="Se déconnecter">
                <Icon name="logout" size={16} />
              </button>
            </span>
            </>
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
            <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
              <button className="secondary small" onClick={locate} disabled={locating}>
                <Icon name="pin" size={16} /> {locating ? 'Localisation…' : here ? 'Actualiser ma position' : 'Ma position'}
              </button>
              <button className="secondary small" onClick={() => setShowMap(!showMap)} aria-expanded={showMap}>
                <Icon name="grid" size={16} /> {showMap ? 'Masquer la carte' : 'Afficher la carte'}
              </button>
              {here && <span className="muted small">Parkings triés du plus proche au plus loin.</span>}
            </div>
            {geoError && <div className="msg error"><Icon name="alert" /> {geoError}</div>}
            {showMap && parkings.length > 0 && (
              online
                ? <ParkingMap parkings={parkings} me={here} selected={selected} onReserve={reserveAt} />
                : <div className="panel empty">La carte n'est pas disponible hors connexion. La liste ci-dessous reste à jour.</div>
            )}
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
              {visible.map(({ parking: p, meters }) => (
                <ParkingCard
                  key={p.id}
                  parking={p}
                  slotEvents={slotEvents}
                  selected={p.id === selected}
                  onReserve={() => reserveAt(p.id)}
                  distanceLabel={meters !== null ? fmtDistance(meters) : undefined}
                />
              ))}
            </div>
          </section>

          <aside className="sidebar">
            <AuthPanel me={me} loggedIn={loggedIn} />
            {loggedIn && <Notifications key={me?.id ?? 'anon'} ownerId={me?.id ?? null} signal={notificationSignal} onUnread={setUnread} />}
            <ReservationForm parkings={parkings} loggedIn={loggedIn} parkingId={selected} onParkingChange={setSelected} />
            {/* key : conversation effacée à la connexion / déconnexion */}
            <Assistant key={session?.accessToken ? 'in' : 'out'} loggedIn={loggedIn} />
          </aside>
        </div>
      </main>
    </>
  )
}
