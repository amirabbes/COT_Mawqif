import { useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../api/client'
import { connectLive } from '../api/live'
import type { LiveStatus } from '../api/live'
import type { Alert, Command, LiveMessage, Parking, Slot, Thing } from '../api/types'
import { notify } from '../toast'

/** Point de la courbe d'occupation (tous parkings), relevé à chaque changement pendant la session. */
export interface OccupancyPoint {
  t: number
  rate: number
}

const ALERT_LABEL: Record<string, string> = {
  parking_full: 'Parking complet',
  wrong_parking: 'Mauvais stationnement',
  plate_refused: 'Plaque refusée',
  thing_offline: 'Objet hors ligne',
  unauthorized_access: 'Accès non autorisé',
}

const rateOf = (list: Parking[]) => {
  const total = list.reduce((n, p) => n + p.totalSlots, 0)
  return total ? list.reduce((n, p) => n + p.totalSlots - p.freeSlots, 0) / total : 0
}

export interface AdminData {
  parkings: Parking[]
  slots: Record<string, Slot[]>
  things: Thing[]
  alerts: Alert[]
  /** Commandes de barrière vues pendant cette session (la plus récente d'abord). */
  commands: Command[]
  /** Derniers messages WebSocket reçus (le plus récent d'abord). */
  log: LiveMessage[]
  /** Taux d'occupation global relevé pendant la session (le plus ancien d'abord). */
  occupancy: OccupancyPoint[]
  live: LiveStatus
  error: string | null
  setAlert: (alert: Alert) => void
  addCommand: (command: Command) => void
}

const upsert = <T extends { id: string }>(list: T[], item: T): T[] =>
  list.some((x) => x.id === item.id) ? list.map((x) => (x.id === item.id ? item : x)) : [item, ...list]

/** Charge les données de l'exploitant (REST) puis les tient à jour avec le WebSocket "admin" (jeton obligatoire). */
export function useAdminData(enabled: boolean): AdminData {
  const [parkings, setParkings] = useState<Parking[]>([])
  const [slots, setSlots] = useState<Record<string, Slot[]>>({})
  const [things, setThings] = useState<Thing[]>([])
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [commands, setCommands] = useState<Command[]>([])
  const [log, setLog] = useState<LiveMessage[]>([])
  const [occupancy, setOccupancy] = useState<OccupancyPoint[]>([])
  // Dernière liste connue, lue par le gestionnaire WebSocket pour calculer l'occupation sans attendre le rendu.
  const latestParkings = useRef<Parking[]>([])
  const [live, setLive] = useState<LiveStatus>('closed')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!enabled) return
    let cancelled = false
    const fail = (e: unknown) => {
      if (!cancelled) setError(e instanceof ApiError ? `${e.status} — ${e.message}` : 'Erreur inattendue')
    }

    // Relancé à chaque (re)connexion du WebSocket : les changements manqués pendant une coupure sont rattrapés.
    const load = () => {
      api.listParkings().then(async (list) => {
        if (cancelled) return
        latestParkings.current = list
        setParkings(list)
        setOccupancy((h) => [...h, { t: Date.now(), rate: rateOf(list) }].slice(-240))
        const entries = await Promise.all(list.map(async (p) => [p.id, await api.listSlots(p.id)] as const))
        if (!cancelled) setSlots(Object.fromEntries(entries))
      }).catch(fail)
      api.listThings().then((l) => { if (!cancelled) setThings(l) }).catch(fail)
      api.listAlerts({ limit: 50 }).then((l) => { if (!cancelled) setAlerts(l) }).catch(fail)
    }
    load()

    const stop = connectLive(
      'admin',
      (message) => {
        setLog((current) => [message, ...current].slice(0, 100))
        switch (message.type) {
          case 'parking_updated':
            latestParkings.current = upsert(latestParkings.current, message.data)
            setParkings(latestParkings.current)
            setOccupancy((h) => [...h, { t: Date.now(), rate: rateOf(latestParkings.current) }].slice(-240))
            break
          case 'slot_updated': {
            const slot = message.data
            setSlots((c) => {
              const list = c[slot.parkingId] ?? []
              const next = list.some((s) => s.id === slot.id) ? list.map((s) => (s.id === slot.id ? slot : s)) : [...list, slot]
              return { ...c, [slot.parkingId]: next.sort((a, b) => a.number - b.number) }
            })
            break
          }
          case 'thing_status':
            setThings((c) => upsert(c, message.data))
            break
          case 'alert_created': {
            const a = message.data
            setAlerts((c) => upsert(c, a))
            notify(a.type === 'parking_full' ? 'warn' : 'bad', ALERT_LABEL[a.type] ?? a.type,
              [a.slot != null ? `place ${a.slot}` : null, a.plate, a.message].filter(Boolean).join(' · '))
            break
          }
          case 'command_ack':
            setCommands((c) => upsert(c, message.data))
            if (message.data.status !== 'sent') {
              notify(message.data.status === 'executed' ? 'ok' : 'bad', 'Barrière',
                message.data.status === 'executed' ? 'Commande exécutée' : `Commande ${message.data.status === 'rejected' ? 'rejetée' : 'expirée'}`)
            }
            break
        }
      },
      (status) => {
        setLive(status)
        if (status === 'open') { setError(null); load() }
      },
      true,
    )

    return () => {
      cancelled = true
      stop()
    }
  }, [enabled])

  return {
    parkings, slots, things, alerts, commands, log, occupancy, live, error,
    setAlert: (alert) => setAlerts((c) => upsert(c, alert)),
    addCommand: (command) => setCommands((c) => upsert(c, command)),
  }
}
