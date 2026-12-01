import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Identity, Role } from '../api/types'
import { errorText, ROLE_LABEL } from '../format'
import { Icon } from './Icon'

const ROLES: Role[] = ['DRIVER', 'OPERATOR', 'ADMIN']
const ROLE_BADGE: Record<Role, string> = { DRIVER: '', OPERATOR: 'info', ADMIN: 'warn' }

/** Gestion des comptes (rôle ADMIN, scope iam:manage). Un opérateur obtient 403 s'il appelle cette API. */
export function Accounts() {
  const [identities, setIdentities] = useState<Identity[]>([])
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [roles, setRoles] = useState<Role[]>(['OPERATOR'])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const [reload, setReload] = useState(0)
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    api.listIdentities()
      .then((l) => { if (!cancelled) setIdentities(l) })
      .catch((e: unknown) => { if (!cancelled) setMessage({ kind: 'error', text: errorText(e) }) })
    return () => { cancelled = true }
  }, [reload])

  async function create(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setMessage(null)
    try {
      const created = await api.createIdentity({ username, password, roles })
      setMessage({ kind: 'ok', text: `Compte « ${created.username} » créé.` })
      setUsername('')
      setPassword('')
      setReload((n) => n + 1)
    } catch (err) {
      setMessage({ kind: 'error', text: errorText(err) })
    } finally {
      setBusy(false)
    }
  }

  function toggle(role: Role) {
    setRoles((current) => (current.includes(role) ? current.filter((r) => r !== role) : [...current, role]))
  }

  const q = search.trim().toLowerCase()
  const shown = identities.filter((i) => !q || i.username.toLowerCase().includes(q))

  return (
    <>
      <div className="page-title">
        <h1>Comptes</h1>
        <span className="muted">{identities.length} compte{identities.length > 1 ? 's' : ''}</span>
      </div>

      <section className="panel">
        <div className="panel-head"><h2><Icon name="plus" /> Nouveau compte</h2></div>
        <form onSubmit={create} className="stack">
          <div className="two-cols">
            <label className="field">
              Nom d'utilisateur
              <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="off" required />
            </label>
            <label className="field">
              Mot de passe (8 caractères min.)
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={8} autoComplete="new-password" required />
            </label>
          </div>
          <div className="field">
            Rôles
            <div className="chips">
              {ROLES.map((r) => (
                <button type="button" key={r} className={`chip ${roles.includes(r) ? 'active' : ''}`} onClick={() => toggle(r)} aria-pressed={roles.includes(r)}>
                  {roles.includes(r) && <Icon name="check" size={12} />} {ROLE_LABEL[r]}
                </button>
              ))}
            </div>
          </div>
          {message && <div className={`msg ${message.kind} fade-in`}><Icon name={message.kind === 'ok' ? 'check' : 'alert'} /> {message.text}</div>}
          <div>
            <button disabled={roles.length === 0 || busy}>
              <Icon name="plus" size={16} /> {busy ? 'Création…' : 'Créer le compte'}
            </button>
          </div>
        </form>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2><Icon name="users" /> Comptes existants</h2>
          <input type="search" placeholder="Rechercher…" value={search} onChange={(e) => setSearch(e.target.value)} style={{ maxWidth: 220 }} />
        </div>
        <div className="tablewrap">
          <table>
            <thead><tr><th>Utilisateur</th><th>Rôles</th><th>Scopes</th><th>Créé le</th></tr></thead>
            <tbody>
              {shown.map((i) => (
                <tr key={i.id}>
                  <td>
                    <span className="row" style={{ gap: 8, flexWrap: 'nowrap' }}>
                      <span className="avatar" style={{ width: 26, height: 26, fontSize: '0.75rem' }}>{i.username.slice(0, 1)}</span>
                      <b>{i.username}</b>
                    </span>
                  </td>
                  <td>
                    <span className="row" style={{ gap: 4 }}>
                      {i.roles.map((r) => <span key={r} className={`badge plain ${ROLE_BADGE[r]}`}>{ROLE_LABEL[r] ?? r}</span>)}
                    </span>
                  </td>
                  <td className="muted small mono">{i.scope ?? '—'}</td>
                  <td>{i.createdAt ? new Date(i.createdAt).toLocaleDateString('fr-FR') : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}
