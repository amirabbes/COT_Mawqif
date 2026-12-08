import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { Parking } from '../api/types'
import { level, positionOf, routeUrl } from '../geo'
import type { Position } from '../geo'

interface Props {
  parkings: Parking[]
  /** Position de l'automobiliste, si elle a été partagée. */
  me: Position | null
  selected: string
  onReserve: (parkingId: string) => void
}

const STATUS = { ok: 'Disponible', warn: 'Presque complet', bad: 'Complet' } as const

/** Marqueur : une pastille avec le nombre de places libres, colorée selon la disponibilité. */
function pin(p: Parking, selected: boolean): L.DivIcon {
  const lvl = level(p.freeSlots, p.totalSlots)
  return L.divIcon({
    className: '',
    html: `<div class="map-pin ${lvl}${selected ? ' selected' : ''}" aria-hidden="true"><b>${p.freeSlots}</b></div>`,
    iconSize: [38, 46],
    iconAnchor: [19, 46],
    popupAnchor: [0, -42],
  })
}

/** Contenu de la bulle, construit en DOM pour brancher le bouton « Réserver ici » sans HTML injecté. */
function popup(p: Parking, onReserve: (id: string) => void): HTMLElement {
  const lvl = level(p.freeSlots, p.totalSlots)
  const box = document.createElement('div')
  box.className = 'map-popup'
  const title = document.createElement('strong')
  title.textContent = p.name
  const free = document.createElement('div')
  free.textContent = `${p.freeSlots} / ${p.totalSlots} places libres · ${STATUS[lvl]}`
  const actions = document.createElement('div')
  actions.className = 'map-popup-actions'
  const reserve = document.createElement('button')
  reserve.type = 'button'
  reserve.textContent = 'Réserver ici'
  reserve.disabled = lvl === 'bad'
  reserve.addEventListener('click', () => onReserve(p.id))
  actions.append(reserve)
  const pos = positionOf(p)
  if (pos) {
    const route = document.createElement('a')
    route.href = routeUrl(pos)
    route.target = '_blank'
    route.rel = 'noreferrer'
    route.textContent = 'Itinéraire'
    actions.append(route)
  }
  box.append(title, free, actions)
  return box
}

/** Carte OpenStreetMap des parkings (Leaflet), mise à jour en direct avec les places libres. */
export function ParkingMap({ parkings, me, selected, onReserve }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const markers = useRef(new Map<string, L.Marker>())
  const meMarker = useRef<L.CircleMarker | null>(null)
  const fitted = useRef(false)
  // Toujours la dernière fonction, sans recréer les bulles à chaque rendu.
  const reserveRef = useRef(onReserve)
  useEffect(() => { reserveRef.current = onReserve }, [onReserve])

  useEffect(() => {
    if (!box.current) return
    const m = L.map(box.current, { zoomControl: true, attributionControl: true }).setView([36.8065, 10.1815], 11)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(m)
    map.current = m
    const all = markers.current
    return () => {
      m.remove()
      map.current = null
      all.clear()
      meMarker.current = null
      fitted.current = false
    }
  }, [])

  // Marqueurs : créés, mis à jour (places libres) ou retirés selon la liste reçue.
  useEffect(() => {
    const m = map.current
    if (!m) return
    const seen = new Set<string>()
    for (const p of parkings) {
      const pos = positionOf(p)
      if (!pos) continue
      seen.add(p.id)
      const content = popup(p, (id) => { m.closePopup(); reserveRef.current(id) })
      const existing = markers.current.get(p.id)
      if (existing) {
        existing.setLatLng([pos.lat, pos.lon]).setIcon(pin(p, p.id === selected)).setPopupContent(content)
      } else {
        const marker = L.marker([pos.lat, pos.lon], { icon: pin(p, p.id === selected), title: p.name, keyboard: true })
          .bindPopup(content)
          .addTo(m)
        markers.current.set(p.id, marker)
      }
    }
    for (const [id, marker] of markers.current) {
      if (!seen.has(id)) {
        marker.remove()
        markers.current.delete(id)
      }
    }
  }, [parkings, selected])

  // Position de l'automobiliste.
  useEffect(() => {
    const m = map.current
    if (!m) return
    if (!me) {
      meMarker.current?.remove()
      meMarker.current = null
      return
    }
    if (meMarker.current) meMarker.current.setLatLng([me.lat, me.lon])
    else {
      meMarker.current = L.circleMarker([me.lat, me.lon], {
        radius: 8, color: '#ffffff', weight: 3, fillColor: '#1d5bd8', fillOpacity: 1,
      }).bindTooltip('Vous êtes ici').addTo(m)
    }
    fitted.current = false
  }, [me])

  // Cadrage : tous les parkings (et l'automobiliste), une fois les positions connues.
  useEffect(() => {
    const m = map.current
    if (!m || fitted.current) return
    const points = parkings.map(positionOf).filter((p): p is Position => p !== null)
    if (me) points.push(me)
    if (points.length === 0) return
    if (points.length === 1) m.setView([points[0].lat, points[0].lon], 16)
    else m.fitBounds(L.latLngBounds(points.map((p) => [p.lat, p.lon])), { padding: [36, 36], maxZoom: 16 })
    fitted.current = true
  }, [parkings, me])

  const located = parkings.filter((p) => positionOf(p) !== null).length

  return (
    <div className="stack" style={{ gap: 6 }}>
      <div ref={box} className="parking-map" role="region" aria-label="Carte des parkings" />
      {located < parkings.length && (
        <div className="muted small">
          {parkings.length - located} parking{parkings.length - located > 1 ? 's' : ''} sans position : visible{parkings.length - located > 1 ? 's' : ''} seulement dans la liste.
        </div>
      )}
    </div>
  )
}
