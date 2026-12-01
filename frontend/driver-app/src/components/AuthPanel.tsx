import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError, login, logout } from '../api/client'
import type { Me } from '../api/types'
import { Icon } from './Icon'

interface Props {
  me: Me | null
  loggedIn: boolean
}

const ROLE_LABEL: Record<string, string> = { DRIVER: 'Automobiliste', OPERATOR: 'Exploitant', ADMIN: 'Administrateur' }

/** Connexion / inscription / déconnexion. Les parkings restent consultables sans compte. */
export function AuthPanel({ me, loggedIn }: Props) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (mode === 'login') await login(username, password)
      else await api.register(username, password)
      setPassword('')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erreur inattendue')
    } finally {
      setBusy(false)
    }
  }

  function switchMode(next: 'login' | 'register') {
    setMode(next)
    setError(null)
  }

  if (loggedIn) {
    return (
      <section className="panel fade-in" id="compte">
        <div className="row">
          <span className="avatar" style={{ width: 44, height: 44, fontSize: '1.1rem' }}>{me?.username.slice(0, 1) ?? '·'}</span>
          <div className="grow">
            <div style={{ fontWeight: 700 }}>{me?.username ?? '…'}</div>
            <div className="row" style={{ gap: 6, marginTop: 4 }}>
              {me?.roles.map((r) => <span key={r} className="badge info plain">{ROLE_LABEL[r] ?? r}</span>)}
            </div>
          </div>
        </div>
        {me && (
          <div className="muted small">
            Session valide jusqu'à {new Date(me.expires_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })} (renouvelée automatiquement)
          </div>
        )}
        <button className="secondary" onClick={logout}>
          <Icon name="logout" size={16} /> Se déconnecter
        </button>
      </section>
    )
  }

  return (
    <section className="panel" id="compte">
      <div className="panel-head">
        <h2><Icon name="user" /> {mode === 'login' ? 'Connexion' : 'Créer un compte'}</h2>
      </div>
      <div className="segmented" style={{ width: '100%' }}>
        <button type="button" className={`grow ${mode === 'login' ? 'active' : ''}`} onClick={() => switchMode('login')}>Connexion</button>
        <button type="button" className={`grow ${mode === 'register' ? 'active' : ''}`} onClick={() => switchMode('register')}>Inscription</button>
      </div>
      <form onSubmit={submit} className="stack">
        <label className="field">
          Nom d'utilisateur
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required />
        </label>
        <label className="field">
          Mot de passe
          <div style={{ position: 'relative' }}>
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              minLength={mode === 'register' ? 8 : undefined}
              required
              style={{ paddingRight: 44 }}
            />
            <button
              type="button"
              className="ghost"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
              style={{ position: 'absolute', right: 4, top: 4, padding: '6px 8px' }}
            >
              <Icon name="eye" size={16} />
            </button>
          </div>
          {mode === 'register' && <span className="muted small" style={{ fontWeight: 400 }}>8 caractères minimum</span>}
        </label>
        {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
        <button className="block" disabled={busy}>
          {busy ? 'Veuillez patienter…' : mode === 'login' ? 'Se connecter' : 'Créer mon compte'}
        </button>
      </form>
      {mode === 'login' && (
        <div className="hint">
          Compte de démonstration : <span className="mono">driver / driver12345</span> ·{' '}
          <button type="button" onClick={() => { setUsername('driver'); setPassword('driver12345') }}>Remplir</button>
        </div>
      )}
    </section>
  )
}
