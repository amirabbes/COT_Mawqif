// Position, distance et disponibilité des parkings : partagés par la carte et les cartes de parking.
import type { Parking } from './api/types'

export interface Position {
  lat: number
  lon: number
}

export type Level = 'ok' | 'warn' | 'bad'

/** Niveau de disponibilité : vert, orange (moins de 20 % de places libres) ou rouge (complet). */
export function level(free: number, total: number): Level {
  if (free <= 0) return 'bad'
  return total > 0 && free / total < 0.2 ? 'warn' : 'ok'
}

/** Position du parking, si le backend la connaît (lat/lon peuvent être null ou absents). */
export function positionOf(p: Parking): Position | null {
  return p.lat != null && p.lon != null ? { lat: p.lat, lon: p.lon } : null
}

/** Distance à vol d'oiseau en mètres (formule de haversine). */
export function distance(a: Position, b: Position): number {
  const rad = (d: number) => (d * Math.PI) / 180
  const dLat = rad(b.lat - a.lat)
  const dLon = rad(b.lon - a.lon)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2
  return 2 * 6_371_000 * Math.asin(Math.sqrt(h))
}

/** « à 350 m », « à 1,2 km ». */
export function fmtDistance(meters: number): string {
  if (meters < 1000) return `à ${Math.max(10, Math.round(meters / 10) * 10)} m`
  return `à ${(meters / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} km`
}

/** Itinéraire en voiture jusqu'au parking (Google Maps, ouvre l'application sur mobile). */
export function routeUrl(p: Position): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}&travelmode=driving`
}
