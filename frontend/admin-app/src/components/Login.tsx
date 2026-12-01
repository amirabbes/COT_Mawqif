import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, login } from '../api/client'
import { Icon } from './Icon'

/** Connexion exploitant. Seuls les comptes OPERATOR / ADMIN sont acceptés par le client admin-app. */
export function Login() {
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
      await login(username, password)
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) setError("Ce compte n'a pas accès à la console exploitant.")
      else if (err instanceof ApiError && (err.status === 400 || err.status === 401)) setError('Identifiant ou mot de passe incorrect.')
      else setError(err instanceof ApiError ? err.message : 'Erreur inattendue')
    } finally {
      setBusy(false)
    }
  }

  const fill = (u: string, p: string) => { setUsername(u); setPassword(p); setError(null) }

  return (
    <div className="auth-screen">
      <form className="auth-card fade-in" onSubmit={submit}>
        <div className="row">
          <div className="logo">P</div>
          <div>
            <div style={{ fontWeight: 800, fontSize: '1.25rem' }}>Mawqif</div>
            <div className="muted small">Console exploitant</div>
          </div>
        </div>
        <div>
          <h1 style={{ fontSize: '1.3rem' }}>Connexion</h1>
          <p className="muted">Supervision des parkings, alertes et barrières en temps réel.</p>
        </div>
        <label className="field">
          Nom d'utilisateur
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required autoFocus />
        </label>
        <label className="field">
          Mot de passe
          <div style={{ position: 'relative' }}>
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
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
        </label>
        {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
        <button className="block" disabled={busy}>
          <Icon name="key" size={16} /> {busy ? 'Connexion…' : 'Se connecter'}
        </button>
        <div className="hint">
          Comptes de démonstration :{' '}
          <button type="button" onClick={() => fill('admin', 'admin12345')}>admin</button> ·{' '}
          <button type="button" onClick={() => fill('operator', 'operator12345')}>operator</button>
          <div style={{ marginTop: 4 }}>Un compte automobiliste est refusé (403).</div>
        </div>
      </form>
    </div>
  )
}
