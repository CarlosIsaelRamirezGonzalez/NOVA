/**
 * Protocolo del WebSocket con el servidor: lo que llega y lo que se manda.
 *
 * Los nombres de los campos van en `snake_case` porque así los envía y los valida el backend
 * (`services/schemas.py`). Cambiar algo aquí exige cambiarlo allá.
 */

import type { BrowserAction, BrowserResult } from '@/browser/actions'
import type { Gesture } from '@/camera/gestures'
import type { EmotionComponent } from '@/character/emotions'

/** Un recuerdo de Nova, tal como lo envía el servidor. */
export type BrainMemory = {
  id: number
  kind: 'fact' | 'preference' | 'person' | 'event' | 'plan' | 'moment'
  content: string
  importance: number
  emotions: { components: EmotionComponent[] }
  created_at: number
}

/** Lo que muestra la vista del cerebro. */
export type Brain = {
  memories: BrainMemory[]
  links: { source: number; target: number; strength: number }[]
  mood: EmotionComponent[]
}

/** Lo último que recordó Nova y cuándo, en el reloj de la animación. */
export type Recall = {
  ids: number[]
  at: number
}

/** Para qué fue una llamada a una API. */
export type UsagePurpose = 'conversation' | 'memory' | 'search' | 'report' | 'browser' | 'writing' | 'glance' | 'voice'

/** Gasto de un día, para la gráfica. */
export type UsageDay = {
  day: string
  conversation: number
  memory: number
  search: number
  report: number
  browser: number
  writing: number
  glance: number
}

/** Lo que muestra la vista de gastos. */
export type Usage = {
  today_usd: number
  month_usd: number
  days: UsageDay[]
  services: {
    purpose: UsagePurpose
    calls: number
    input_tokens: number
    output_tokens: number
    searches: number
    credits: number
    cost_usd: number
  }[]
  voice: { tier: string; used: number; limit: number; resets_at: number | null } | null
}

/** Lo que se ve en una foto; son valores fijos, en inglés como los manda el backend. */
export type VisualObservation = {
  person_count: number
  top_type: string
  top_color: string
  headwear: string
  glasses: string
  hair_length: string
  facial_hair: string
}

/** Lo que Nova ha notado de cómo te ves. */
export type VisualProfile = {
  trends: { field: keyof VisualObservation; value: string; count: number; total: number; recent_value: string | null }[]
  observations: { id: number; created_at: number; observation: VisualObservation }[]
  min_observations: number
  face_enrolled: boolean
}

/** En qué va la escucha del micrófono del servidor. */
export type ListenState = 'off' | 'loading' | 'waiting' | 'hearing' | 'conversing' | 'transcribing' | 'error'

/** Qué puede hacer el servidor: la versión web no tiene micrófono propio, escritorio ni caras. */
export type Capabilities = { microphone: boolean; desktop: boolean; faces: boolean }

/** Eventos JSON que envía el servidor; el audio llega aparte, como binario. */
export type ServerEvent =
  | ({ type: 'capabilities' } & Capabilities)
  | { type: 'email_done'; sent: boolean; subject: string; message: string }
  | { type: 'token'; text: string }
  | { type: 'emotion'; components: { name: string; intensity: number }[] }
  | { type: 'photo_request'; request_id: string; remaining: number; ambient: boolean }
  | { type: 'proactive' }
  | { type: 'search_start'; query: string }
  | { type: 'search_done'; sources: string[] }
  | { type: 'move'; place: string }
  | { type: 'write_start' }
  | { type: 'write_done' }
  | { type: 'browse_start'; task: string }
  | { type: 'browse_done' }
  | { type: 'browser_action'; request_id: string; action: BrowserAction }
  | { type: 'interrupted' }
  | ({ type: 'brain' } & Brain)
  | ({ type: 'usage' } & Usage)
  | ({ type: 'visual_profile' } & VisualProfile)
  | { type: 'listen_state'; state: ListenState }
  | { type: 'heard'; text: string }
  | { type: 'greeting' }
  | { type: 'recall'; memory_ids: number[] }
  | { type: 'gesture_reaction'; gesture: Gesture }
  | { type: 'history'; replace: boolean; messages: { role: 'user' | 'assistant'; text: string }[] }
  | { type: 'done' }
  | { type: 'error'; message: string }

/** Mensajes que la interfaz manda al servidor. */
export type ClientMessage =
  | { type: 'auth'; token: string }
  | { type: 'chat'; text: string; camera_on: boolean; browser_on: boolean }
  | { type: 'photo'; request_id: string; data_url: string | null }
  | ({ type: 'browser_result'; request_id: string } & BrowserResult)
  | { type: 'gesture'; name: Gesture }
  | { type: 'interrupt' }
  | { type: 'calm' }
  | { type: 'listen'; enabled: boolean }
  | { type: 'mic_gate'; open: boolean; camera_on: boolean }
  | { type: 'brain' }
  | { type: 'usage' }
  | { type: 'visual_profile' }
  | { type: 'forget_memory'; memory_id: number }
  | { type: 'forget_visual'; observation_id: number | null }
  | { type: 'forget_face' }

/**
 * Eventos que pertenecen al turno en curso.
 *
 * Tras interrumpir a Nova se descartan hasta que el servidor confirma el corte con `interrupted`;
 * los demás, como el cerebro o los gastos, se atienden siempre.
 */
export const TURN_EVENTS: ReadonlySet<ServerEvent['type']> = new Set([
  'history',
  'gesture_reaction',
  'photo_request',
  'search_start',
  'search_done',
  'browser_action',
  'browse_start',
  'browse_done',
  'write_start',
  'write_done',
  'emotion',
  'token',
  'done',
  'error',
])
