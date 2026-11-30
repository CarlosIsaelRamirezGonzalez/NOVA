  /**
 * Los mensajes visibles del chat y cómo cambian.
 *
 * Son funciones puras: reciben la lista actual y devuelven una nueva, sin tocar la original, para
 * usarlas dentro de `setMessages`.
 */

import type { Gesture } from '../camera/gestures'
import type { ServerEvent } from '../connection/protocol'

/** Un mensaje visible en el chat. */
export type Message = {
  id: number
  role: 'user' | 'nova' | 'photo' | 'search' | 'browse'
  text: string // en una foto, la imagen como data URL; en una búsqueda o en el navegador, qué hizo
  sources?: string[] // en una búsqueda, los enlaces de donde salió la información
}

/** Da un identificador nuevo a cada mensaje. */
export type NewId = () => number

/** Historial que manda el servidor al conectarse o después de olvidar algo. */
type HistoryEvent = Extract<ServerEvent, { type: 'history' }>

/** Cómo se registra cada gesto en el chat. */
const GESTURE_LABELS: Record<Gesture, string> = {
  middle_finger: '(Le enseñaste el dedo de en medio)',
  thumbs_up: '(Le hiciste pulgar arriba)',
}

/**
 * Agrega un mensaje al final.
 *
 * @param messages - El chat actual.
 * @param role - Quién lo dice o qué es.
 * @param text - Su contenido.
 * @param newId - Genera su identificador.
 * @returns El chat con el mensaje nuevo.
 */
export function addMessage(messages: Message[], role: Message['role'], text: string, newId: NewId): Message[] {
  return [...messages, { id: newId(), role, text }]
}

/**
 * Agrega un gesto como si yo lo hubiera dicho, para que la reacción de Nova tenga contexto.
 *
 * @param messages - El chat actual.
 * @param gesture - El gesto que hice.
 * @param newId - Genera su identificador.
 * @returns El chat con el gesto anotado.
 */
export function addGesture(messages: Message[], gesture: Gesture, newId: NewId): Message[] {
  return addMessage(messages, 'user', GESTURE_LABELS[gesture], newId)
}

/**
 * Suma un fragmento de la respuesta al mensaje de Nova en curso, o empieza uno nuevo.
 *
 * Después de una foto o una búsqueda empieza un mensaje nuevo, para que todo quede en orden.
 *
 * @param messages - El chat actual.
 * @param text - El fragmento que llegó.
 * @param newId - Genera el identificador si hace falta un mensaje nuevo.
 * @returns El chat con el fragmento agregado.
 */
export function appendToken(messages: Message[], text: string, newId: NewId): Message[] {
  const last = messages.at(-1)
  if (last?.role === 'nova') return [...messages.slice(0, -1), { ...last, text: last.text + text }]
  return addMessage(messages, 'nova', text, newId)
}

/**
 * Pone las fuentes de una búsqueda en el último mensaje, si es esa búsqueda.
 *
 * @param messages - El chat actual.
 * @param sources - Los enlaces de donde salió la información.
 * @returns El chat con las fuentes anotadas, o el mismo si el último mensaje no es una búsqueda.
 */
export function attachSources(messages: Message[], sources: string[]): Message[] {
  const last = messages.at(-1)
  if (last?.role !== 'search') return messages
  return [...messages.slice(0, -1), { ...last, sources }]
}

/**
 * Marca con una raya hasta dónde alcanzó a hablar Nova antes de que la cortaran.
 *
 * @param messages - El chat actual.
 * @returns El chat con la marca, o el mismo si lo último no es de Nova.
 */
export function markInterrupted(messages: Message[]): Message[] {
  const last = messages.at(-1)
  if (last?.role !== 'nova') return messages
  return [...messages.slice(0, -1), { ...last, text: `${last.text.trimEnd()} —` }]
}

/**
 * Carga el historial del servidor.
 *
 * Al abrir la página o tras olvidar algo reemplaza el chat; en una reconexión, el chat ya está
 * completo y se deja igual.
 *
 * @param messages - El chat actual.
 * @param history - El historial que mandó el servidor.
 * @param newId - Genera los identificadores.
 * @returns El chat que corresponde mostrar.
 */
export function loadHistory(messages: Message[], history: HistoryEvent, newId: NewId): Message[] {
  if (messages.length > 0 && !history.replace) return messages
  return history.messages.map((message) => ({
    id: newId(),
    role: message.role === 'assistant' ? 'nova' : 'user',
    text: message.text,
  }))
}
