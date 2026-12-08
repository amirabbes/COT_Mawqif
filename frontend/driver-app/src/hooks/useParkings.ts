import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import { connectLive } from '../api/live'
import type { LiveStatus } from '../api/live'
import type { Parking, Slot } from '../api/types'

interface ParkingsState {
  parkings: Parking[]
  /** Dernière version connue de chaque place reçue en direct, par identifiant. */
  slotEvents: Record<string, Slot>
  loading: boolean
  error: string | null
  live: LiveStatus
  /** Dernier signal « nouvelle notification » (compte destinataire + compteur), pour recharger la liste. */
  notificationSignal: { ownerId: string; n: number } | null
}

/** Liste des parkings (REST) mise à jour en direct (WebSocket "parking_updated" et "slot_updated"). */
export function useParkings(): ParkingsState {
  const [parkings, setParkings] = useState<Parking[]>([])
  const [slotEvents, setSlotEvents] = useState<Record<string, Slot>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [live, setLive] = useState<LiveStatus>('connecting')
  const [notificationSignal, setNotificationSignal] = useState<{ ownerId: string; n: number } | null>(null)

  useEffect(() => {
    let cancelled = false

    api
      .listParkings()
      .then((list) => {
        if (!cancelled) setParkings(list)
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : 'Erreur inattendue')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    const stop = connectLive(
      'driver',
      (message) => {
        if (message.type === 'notification_created') {
          const ownerId = message.data.ownerId
          setNotificationSignal((s) => ({ ownerId, n: (s?.n ?? 0) + 1 }))
        }
        if (message.type === 'slot_updated') {
          const slot = message.data
          setSlotEvents((current) => ({ ...current, [slot.id]: slot }))
        }
        if (message.type !== 'parking_updated') return
        const updated = message.data
        setParkings((current) =>
          current.some((p) => p.id === updated.id)
            ? current.map((p) => (p.id === updated.id ? updated : p))
            : [...current, updated],
        )
      },
      setLive,
    )

    return () => {
      cancelled = true
      stop()
    }
  }, [])

  return { parkings, slotEvents, loading, error, live, notificationSignal }
}
