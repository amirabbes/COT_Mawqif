// Types de l'API REST — miroir de docs/contracts/openapi.yaml.
// Si le contrat change, mettre à jour ce fichier (ou le générer :
//   npx openapi-typescript ../../docs/contracts/openapi.yaml -o src/api/schema.d.ts).

export type SlotState = 'free' | 'occupied' | 'reserved'
export type ThingState = 'online' | 'offline'
export type ThingType = 'camera' | 'distance_sensor' | 'barrier' | 'gateway'
export type AlertType = 'parking_full' | 'wrong_parking' | 'plate_refused' | 'thing_offline' | 'unauthorized_access'
export type AlertStatus = 'open' | 'acknowledged'
export type BarrierState = 'open' | 'closed' | 'unknown'
export type CommandStatus = 'sent' | 'executed' | 'rejected' | 'expired'

export interface Parking {
  id: string
  name: string
  lat: number | null
  lon: number | null
  totalSlots: number
  freeSlots: number
  barrierState: BarrierState
  updatedAt: string | null
}

export interface Slot {
  id: string
  parkingId: string
  number: number
  state: SlotState
  plate: string | null
  updatedAt: string | null
}

export interface Thing {
  id: string
  type: ThingType
  parkingId: string | null
  state: ThingState
  lastSeen: string | null
  lastDatum: string | null
}

/** Thing Description W3C (TD 1.1) : seuls les champs affichés sont typés. */
export interface ThingDescription {
  id: string
  title: string
  description?: string
  properties?: Record<string, { title?: string; description?: string }>
  actions?: Record<string, { title?: string; description?: string }>
  events?: Record<string, { title?: string; description?: string }>
  [key: string]: unknown
}

export interface Alert {
  id: string
  parkingId: string
  type: AlertType
  status: AlertStatus
  slot: number | null
  plate: string | null
  message: string | null
  createdAt: string
  acknowledgedAt: string | null
  /** Photo de preuve (mauvais stationnement) : empreinte SHA-256 et heure de prise de vue, sinon null. */
  evidenceSha256?: string | null
  evidenceCapturedAt?: string | null
}

/** Photo de preuve téléchargée avec le jeton, affichée par une URL blob: locale. */
export interface Evidence {
  url: string
  sha256: string | null
  capturedAt: string | null
}

/** Explication d'une alerte par l'agent IA (POST /v1/explain). */
export interface ExplainResponse {
  explanation: string
  /** Actions à suivre, écrites par le système (pas par le modèle). */
  actions: string[]
  sources: string[]
  mode: 'generated' | 'computed'
  promptVersion: number | null
}

/** Rapport d'exploitation (POST /v1/report) : chiffres recopiés du backend, synthèse rédigée par l'IA et contrôlée. */
export interface Report {
  title: string
  period: string
  generatedAt: string
  figures: { label: string; value: string }[]
  synthesis: string
  attention: string[]
  mode: 'generated' | 'computed'
  promptVersion: number | null
  /** Rapport complet en texte (copier, télécharger). */
  text: string
}

export interface Command {
  id: string
  thingId: string
  command: 'open_barrier'
  status: CommandStatus
  issuedAt: string
  expiresAt: string
}

export interface Reservation {
  id: string
  parkingId: string
  plate: string
  from: string
  to: string
  status: 'active' | 'used' | 'cancelled' | 'expired'
  /** Nom du compte qui a réservé. */
  owner?: string
}

export interface CreateReservationRequest {
  parkingId: string
  plate: string
  from: string
  to: string
}

// ---------- Authentification (voir docs/contracts/openapi.yaml, tag auth) ----------

export type Role = 'DRIVER' | 'OPERATOR' | 'ADMIN'

export interface TokenResponse {
  access_token: string
  token_type: 'Bearer'
  expires_in: number
  refresh_token: string
  scope: string
}

export interface Identity {
  id: string
  username: string
  roles: Role[]
  scope?: string
  createdAt?: string
}

export interface Me {
  id: string
  username: string
  roles: Role[]
  scope: string
  client_id: string
  expires_at: string
}

/** Erreur application/problem+json (RFC 9457). */
export interface Problem {
  type?: string
  title: string
  status: number
  detail?: string
  instance?: string
}

export type VisitStatus = 'inside' | 'exited' | 'refused'

/** Passage d'un véhicule : décision d'accès à l'entrée, puis durée et montant à la sortie. */
export interface Visit {
  id: string
  parkingId: string
  plate: string
  status: VisitStatus
  decision: string
  message: string | null
  reservationId: string | null
  entryAt: string | null
  exitAt: string | null
  durationSeconds: number | null
  /** Montant en dinars (TND). */
  amount: number | null
}

/** KPI d'un parking sur une période (GET /parkings/{id}/stats). */
export interface Stats {
  parkingId: string
  from: string
  to: string
  totalSlots: number
  freeSlots: number
  occupancyRate: number
  entries: number
  refused: number
  exits: number
  averageStaySeconds: number | null
  /** Sorties par place pendant la période. */
  rotation: number
  /** Recettes en dinars (TND). */
  revenue: number
  incidents: Partial<Record<AlertType, number>>
  incidentsTotal: number
}

export type ForecastMethod = 'observed' | 'same_hour_last_weeks' | 'same_hour_last_days' | 'current'

export interface OccupancyPoint {
  /** Début de l'heure. */
  t: string
  rate: number
  method: ForecastMethod
  samples: number
}

/** Occupation des 24 dernières heures et prévision (GET /parkings/{id}/forecast). */
export interface Forecast {
  parkingId: string
  generatedAt: string
  currentRate: number
  history: OccupancyPoint[]
  forecast: OccupancyPoint[]
}

/** Plaque interdite (liste noire). */
export interface BlacklistEntry {
  plate: string
  reason: string
  addedBy: string | null
  createdAt: string | null
}

// ---------- WebSocket (voir docs/contracts/README.md) ----------

export type LiveView = 'driver' | 'admin'

export type LiveMessage =
  | { type: 'parking_updated'; data: Parking; ts: string }
  | { type: 'slot_updated'; data: Slot; ts: string }
  | { type: 'thing_status'; data: Thing; ts: string }
  | { type: 'alert_created'; data: Alert; ts: string }
  | { type: 'command_ack'; data: Command; ts: string }
  | { type: 'visit_updated'; data: Visit; ts: string }
