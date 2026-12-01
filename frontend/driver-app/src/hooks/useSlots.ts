import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import type { Slot } from '../api/types'

/**
 * Places d'un parking : chargées en REST, puis remplacées par les versions plus récentes reçues en direct (WebSocket).
 * `enabled` = false : rien n'est chargé (carte repliée).
 */
export function useSlots(parkingId: string | null, slotEvents: Record<string, Slot>, enabled = true) {
  const [loaded, setLoaded] = useState<Slot[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!enabled || !parkingId) return
    let cancelled = false
    api
      .listSlots(parkingId)
      .then((list) => {
        if (!cancelled) setLoaded(list)
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : 'Erreur inattendue')
      })
    return () => {
      cancelled = true
    }
  }, [parkingId, enabled])

  const slots = (loaded ?? []).map((s) => {
    const live = slotEvents[s.id]
    return live && (live.updatedAt ?? '') >= (s.updatedAt ?? '') ? live : s
  })
  return { slots, loading: loaded === null && !error, error }
}
