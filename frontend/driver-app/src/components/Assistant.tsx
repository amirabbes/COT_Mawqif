import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ApiError } from '../api/client'
import type { AskResponse, AssistantTurn } from '../api/types'
import { Icon } from './Icon'

interface Message {
  role: 'user' | 'assistant'
  content: string
  sources?: AskResponse['sources']
  live?: boolean
  extract?: boolean
}

const SUGGESTIONS = [
  'Combien coûte 2 heures de stationnement ?',
  'Reste-t-il des places maintenant ?',
  'Pourquoi la barrière ne s\'est pas ouverte ?',
]

/** Nombre d'échanges renvoyés au service pour les questions de suivi (le service en garde au plus 8). */
const HISTORY = 6

function errorText(err: unknown): string {
  if (!(err instanceof ApiError)) return 'Erreur inattendue.'
  if (err.status === 0) return 'Assistant injoignable : le service est-il démarré (port 8090) ?'
  if (err.status === 401) return 'Votre session a expiré : reconnectez-vous.'
  if (err.status === 422) return 'Question trop courte ou trop longue (2 à 1000 caractères).'
  return typeof err.message === 'string' ? err.message : 'L\'assistant est momentanément indisponible.'
}

/** Assistant en langage naturel : règlement, tarifs et places libres. Il ne fait aucune action. */
export function Assistant({ loggedIn }: { loggedIn: boolean }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages, busy])

  async function ask(text: string) {
    const q = text.trim()
    if (q.length < 2 || busy) return
    const history: AssistantTurn[] = messages.slice(-HISTORY).map(({ role, content }) => ({ role, content: content.slice(0, 2000) }))
    setMessages((m) => [...m, { role: 'user', content: q }])
    setQuestion('')
    setBusy(true)
    setError(null)
    try {
      const r = await api.ask(q, history)
      setMessages((m) => [...m, { role: 'assistant', content: r.answer, sources: r.sources, live: r.usedLiveData, extract: r.mode === 'extract' }])
    } catch (err) {
      setError(errorText(err))
      // La question reste dans le champ pour pouvoir la renvoyer.
      setMessages((m) => m.slice(0, -1))
      setQuestion(q)
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    void ask(question)
  }

  return (
    <section className="panel" id="assistant" aria-labelledby="assistant-title">
      <div className="panel-head">
        <h2 id="assistant-title"><Icon name="info" /> Assistant</h2>
        {messages.length > 0 && (
          <button className="ghost small" onClick={() => { setMessages([]); setError(null) }} title="Nouvelle conversation">
            <Icon name="refresh" size={14} /> Effacer
          </button>
        )}
      </div>
      {!loggedIn ? (
        <div className="msg info"><Icon name="info" /> Connectez-vous pour poser une question sur les tarifs, l'accès ou les places libres.</div>
      ) : (
        <>
          {messages.length === 0 && (
            <div className="stack" style={{ gap: 8 }}>
              <div className="muted small">Questions sur le règlement, les tarifs, l'entrée sans ticket ou les places libres.</div>
              <div className="chat-suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} type="button" className="secondary small" onClick={() => void ask(s)} disabled={busy}>{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.length > 0 && (
            <div className="chat-log" aria-live="polite">
              {messages.map((m, i) => (
                <div key={i} className={`chat-msg ${m.role}`}>
                  <div className="chat-bubble">{m.content}</div>
                  {m.role === 'assistant' && ((m.sources?.length ?? 0) > 0 || m.live || m.extract) && (
                    <div className="chat-sources">
                      {m.sources?.map((s) => <span key={s.n}>[{s.n}] {s.title}</span>)}
                      {m.live && <span><Icon name="activity" size={12} /> places en direct</span>}
                      {m.extract && <span title="Passages du règlement renvoyés tels quels, sans modèle d'IA"><Icon name="info" size={12} /> extrait du règlement</span>}
                    </div>
                  )}
                </div>
              ))}
              {busy && <div className="chat-msg assistant"><div className="chat-bubble typing" aria-label="Réponse en cours"><span /><span /><span /></div></div>}
              <div ref={end} />
            </div>
          )}
          {error && <div className="msg error"><Icon name="alert" /> {error}</div>}
          <form onSubmit={submit} className="chat-form">
            <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Votre question…"
              aria-label="Votre question" maxLength={1000} disabled={busy} />
            <button disabled={busy || question.trim().length < 2} aria-label="Envoyer"><Icon name="arrow" size={16} /></button>
          </form>
          <div className="muted small">
            L'assistant explique les règles ; il ne peut ni ouvrir la barrière ni modifier une réservation. Réponses générées par IA, à vérifier en cas de doute auprès de l'exploitant.
          </div>
        </>
      )}
    </section>
  )
}
