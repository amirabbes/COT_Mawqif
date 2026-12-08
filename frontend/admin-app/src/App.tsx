import { useState } from 'react'
import { logout } from './api/client'
import { Access } from './components/Access'
import { Accounts } from './components/Accounts'
import { Alerts } from './components/Alerts'
import { Dashboard } from './components/Dashboard'
import { EventLog } from './components/EventLog'
import { Icon } from './components/Icon'
import type { IconName } from './components/Icon'
import { Login } from './components/Login'
import { Reservations } from './components/Reservations'
import { Things } from './components/Things'
import { Toasts } from './components/Toasts'
import { ROLE_LABEL } from './format'
import { useAdminData } from './hooks/useAdminData'
import { useSession } from './hooks/useSession'

type Tab = 'dashboard' | 'alerts' | 'access' | 'reservations' | 'things' | 'accounts' | 'log'

const LIVE_LABEL = { open: 'Temps réel', connecting: 'Connexion…', closed: 'Hors ligne' } as const

interface NavItem {
  id: Tab
  label: string
  icon: IconName
  badge?: number
}

export default function App() {
  const { session, me } = useSession()
  const data = useAdminData(session !== null)
  const [tab, setTab] = useState<Tab>('dashboard')

  if (!session) return <Login />

  const isAdmin = me?.roles.includes('ADMIN') ?? false
  const openAlerts = data.alerts.filter((a) => a.status === 'open').length
  const offline = data.things.filter((t) => t.state === 'offline').length

  const operations: NavItem[] = [
    { id: 'dashboard', label: 'Tableau de bord', icon: 'grid' },
    { id: 'alerts', label: 'Alertes', icon: 'bell', badge: openAlerts },
    { id: 'access', label: 'Passages', icon: 'gate' },
    { id: 'reservations', label: 'Réservations', icon: 'calendar' },
    { id: 'things', label: 'Objets connectés', icon: 'cpu', badge: offline },
  ]
  const tools: NavItem[] = [
    { id: 'log', label: 'Flux temps réel', icon: 'activity' },
    ...(isAdmin ? [{ id: 'accounts' as const, label: 'Comptes', icon: 'users' as const }] : []),
  ]

  const navButton = (item: NavItem) => (
    <button key={item.id} className={tab === item.id ? 'active' : ''} onClick={() => setTab(item.id)} aria-current={tab === item.id ? 'page' : undefined}>
      <Icon name={item.icon} /> {item.label}
      {item.badge ? <span className="nav-badge">{item.badge}</span> : null}
    </button>
  )

  return (
    <>
      <header className="app-header" style={{ minHeight: 60 }}>
        <div className="brand">
          <div className="logo">P</div>
          <div>
            <div className="brand-name">Mawqif</div>
            <div className="brand-sub">Console exploitant</div>
          </div>
        </div>
        <div className="header-actions">
          <span className={`live-pill ${data.live}`} title="Connexion WebSocket au backend">
            <span className="pulse" />
            {LIVE_LABEL[data.live]}
          </span>
          <span className="user-chip">
            <span className="avatar">{me?.username.slice(0, 1) ?? '·'}</span>
            <span className="who">
              {me?.username ?? '…'}
              {me && <span style={{ color: '#a9b8d0' }}> · {me.roles.map((r) => ROLE_LABEL[r] ?? r).join(', ')}</span>}
            </span>
            <button className="icon-btn" onClick={logout} title="Se déconnecter" aria-label="Se déconnecter">
              <Icon name="logout" size={16} />
            </button>
          </span>
        </div>
      </header>

      <Toasts />
      <div className="shell">
        <nav className="nav" aria-label="Navigation principale">
          <div className="nav-label">Exploitation</div>
          {operations.map(navButton)}
          <div className="nav-label">Outils</div>
          {tools.map(navButton)}
        </nav>

        <main className="content">
          {data.error && <div className="msg error"><Icon name="alert" /> {data.error}</div>}
          {tab === 'dashboard' && <Dashboard data={data} onNavigate={setTab} />}
          {tab === 'alerts' && <Alerts data={data} />}
          {tab === 'access' && <Access data={data} />}
          {tab === 'reservations' && <Reservations parkings={data.parkings} />}
          {tab === 'things' && <Things data={data} />}
          {tab === 'log' && <EventLog data={data} />}
          {tab === 'accounts' && isAdmin && <Accounts />}
        </main>
      </div>
    </>
  )
}
