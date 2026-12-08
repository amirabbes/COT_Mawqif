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
// ---------- Assistant IA (assistant/, POST /v1/ask) ----------

export interface AssistantTurn {
  role: 'user' | 'assistant'
  content: string
}

/** Notification adressée à l'automobiliste (mauvais stationnement, entrée refusée...) liée à sa plaque réservée. */
export interface DriverNotification {
  id: string
  alertId: string
  parkingId: string
  type: 'wrong_parking' | 'plate_refused' | 'unauthorized_access' | string
  title: string
  message: string
  plate: string | null
  slot: number | null
  /** Vrai si une photo horodatée est jointe (GET /notifications/{id}/evidence). */
  evidence: boolean
  createdAt: string
  readAt: string | null
}

/** Photo de preuve : image + empreinte SHA-256 et heure de prise de vue renvoyées par l'API. */
export interface Evidence {
  url: string
  sha256: string | null
  capturedAt: string | null
}

/** Explication d'un incident par l'agent IA (POST /v1/explain). */
export interface ExplainResponse {
  explanation: string
  /** Actions à suivre, écrites par le système (pas par le modèle). */
  actions: string[]
  sources: string[]
  mode: 'generated' | 'computed'
  promptVersion: number | null
}

export interface AskResponse {
  answer: string
  /** Sections du règlement fournies au modèle ; [n] dans la réponse renvoie à la source n. */
  sources: { n: number; title: string }[]
  /** Vrai si les places libres en direct ont été consultées. */
  usedLiveData: boolean
  /** "generated" : rédigée par le modèle ; "computed" : calculée par le code ; "extract" : passages du règlement. */
  mode: 'generated' | 'computed' | 'extract'
}

export interface Problem {
  type?: string
  title: string
  status: number
  detail?: string
  instance?: string
}

// ---------- WebSocket (voir docs/contracts/README.md) ----------

export type LiveView = 'driver' | 'admin'

export type LiveMessage =
  | { type: 'parking_updated'; data: Parking; ts: string }
  | { type: 'slot_updated'; data: Slot; ts: string }
  | { type: 'thing_status'; data: Thing; ts: string }
  | { type: 'alert_created'; data: Alert; ts: string }
  | { type: 'command_ack'; data: Command; ts: string }
  /** Signal seulement : le compte ownerId a une nouvelle notification (la PWA la recharge par GET /notifications). */
  | { type: 'notification_created'; data: { ownerId: string }; ts: string }
