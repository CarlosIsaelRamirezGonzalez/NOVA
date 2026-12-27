/** Qué hace la interfaz con cada evento del servidor, agrupados por tema. */

import { runBrowserAction } from '@/browser/actions'
import { takeOneShotPhoto } from '@/camera/useCamera'
import type { useEmotionBlend } from '@/character/useEmotionBlend'
import { addGesture, addMessage, appendToken, attachSources, loadHistory } from '@/chat/messages'
import type { useListening } from '@/listening/useListening'
import type { VoicePlayer } from '@/voice/VoicePlayer'
import type { Reply } from '@/connection/NovaConnection'
import { TURN_EVENTS, type ServerEvent } from '@/connection/protocol'
import type { useTurnState } from '@/connection/useTurnState'

/** Solo la ventana flotante del escritorio se mueve, aunque el pedido llegue a todas. */
const IS_WIDGET = new URLSearchParams(location.search).has('widget')

/** Lo que agrega la app de escritorio para mover la ventana; en el navegador no existe. */
type DesktopMover = { novaDesktop?: { moveTo: (place: string) => void } }

/** Lo que necesitan los manejadores para cambiar la interfaz. */
export type TurnHandlers = {
  turn: ReturnType<typeof useTurnState>
  voice: VoicePlayer
  // Toma una foto con la cámara encendida; `null` si está apagada.
  capturePhoto: () => string | null
  handleViewEvent: (event: ServerEvent) => boolean
  receiveEmotion: ReturnType<typeof useEmotionBlend>['receive']
  setListenState: ReturnType<typeof useListening>['setListenState']
}

/** Grupo al que pertenece cada evento; si el servidor agrega uno y no se agrupa, TypeScript lo marca. */
const EVENT_GROUP: Record<ServerEvent['type'], 'view' | 'device' | 'tool' | 'start' | 'content'> = {
  capabilities: 'view', brain: 'view', recall: 'view', usage: 'view', visual_profile: 'view',
  move: 'device', listen_state: 'device', photo_request: 'device', browser_action: 'device',
  search_start: 'tool', search_done: 'tool', browse_start: 'tool', write_start: 'tool', browse_done: 'tool', write_done: 'tool',
  greeting: 'start', proactive: 'start', heard: 'start', gesture_reaction: 'start', interrupted: 'start',
  email_done: 'content', history: 'content', emotion: 'content', token: 'content', error: 'content', done: 'content',
}

/**
 * Vuelve al reposo cuando el servidor terminó y ya sonó todo el audio.
 *
 * @param handlers - El estado del turno y la voz.
 */
function finishIfDone({ turn, voice }: TurnHandlers) {
  if (turn.turnFinished.current && voice.isSilent) {
    turn.setPhase('idle')
    turn.setWebSearch('none')
  }
}

/**
 * Empieza un turno que no pedí escribiendo: me llamó, habló por su cuenta o dije algo en voz alta.
 *
 * @param turn - El estado del turno.
 */
function beginTurn(turn: TurnHandlers['turn']) {
  turn.discarding.current = false
  turn.turnFinished.current = false
  turn.setPhase('thinking')
}

/**
 * Toma la foto que pidió el servidor y la muestra en el chat, para que se vea qué recibió Nova.
 *
 * @param event - La petición, con cuántas fotos quedan y si es un vistazo por su cuenta.
 * @param reply - Responde por el mismo WebSocket.
 * @param handlers - El estado del turno y la cámara.
 */
async function answerPhoto(event: Extract<ServerEvent, { type: 'photo_request' }>, reply: Reply, { turn, capturePhoto }: TurnHandlers) {
  // Con la cámara apagada, se enciende solo para esta foto, y el punto rojo lo avisa.
  let dataUrl = capturePhoto()
  if (!dataUrl) {
    turn.setIsTakingPhoto(true)
    dataUrl = await takeOneShotPhoto()
    turn.setIsTakingPhoto(false)
  }
  if (dataUrl) {
    const photo = dataUrl
    // Siempre hace su animación de tomar la foto, para que se note cada vez que mira.
    turn.setPhotoCount((count) => count + 1)
    turn.setPhotosRemaining(event.remaining - 1)
    // Un vistazo que da por su cuenta no llena el chat de fotos.
    if (!event.ambient) turn.setMessages((current) => addMessage(current, 'photo', photo, turn.newId))
  }
  reply({ type: 'photo', request_id: event.request_id, data_url: dataUrl })
}

/**
 * Hace lo que pide el servidor en el navegador; lo que cuesta dinero espera a que yo diga que sí.
 *
 * @param event - La acción pedida.
 * @param reply - Responde por el mismo WebSocket.
 * @param turn - El estado del turno, donde queda la pregunta pendiente.
 */
async function answerBrowserAction(event: Extract<ServerEvent, { type: 'browser_action' }>, reply: Reply, turn: TurnHandlers['turn']) {
  // Muestra la pregunta y espera a que yo diga que sí o que no.
  const ask = (question: string) =>
    new Promise<boolean>((resolve) => {
      turn.answerConfirmation.current = resolve
      turn.setConfirmation(question)
    })
  const result = await runBrowserAction(event.action, ask)
  reply({ type: 'browser_result', request_id: event.request_id, ...result })
}

/**
 * Atiende lo que toca al dispositivo: la ventana, el micrófono, la cámara y el navegador.
 *
 * @param event - El evento.
 * @param reply - Responde por el mismo WebSocket.
 * @param handlers - Lo necesario para atenderlo.
 */
function handleDeviceEvent(event: ServerEvent, reply: Reply, handlers: TurnHandlers) {
  switch (event.type) {
    case 'move':
      if (IS_WIDGET) (window as unknown as DesktopMover).novaDesktop?.moveTo(event.place)
      return
    case 'listen_state':
      handlers.setListenState(event.state)
      if (event.state === 'hearing') handlers.voice.playWakeSound()
      return
    case 'photo_request':
      void answerPhoto(event, reply, handlers)
      return
    case 'browser_action':
      void answerBrowserAction(event, reply, handlers.turn)
      return
  }
}

/**
 * Atiende las herramientas: la compu aparece al buscar y se queda mientras Nova cuenta lo que encontró.
 *
 * @param event - El evento.
 * @param turn - El estado del turno.
 */
function handleToolEvent(event: ServerEvent, turn: TurnHandlers['turn']) {
  switch (event.type) {
    case 'search_start':
      turn.setWebSearch('searching')
      turn.setMessages((current) => addMessage(current, 'search', event.query, turn.newId))
      return
    case 'search_done':
      turn.setWebSearch('reading')
      turn.setMessages((current) => attachSources(current, event.sources))
      return
    case 'browse_start':
      turn.setWebSearch('browsing')
      turn.setMessages((current) => addMessage(current, 'browse', event.task, turn.newId))
      return
    case 'write_start':
      turn.setWebSearch('writing')
      return
    case 'browse_done':
    case 'write_done':
      turn.setWebSearch('none')
      return
  }
}

/**
 * Atiende lo que empieza un turno sin que yo escriba, y la confirmación de un corte.
 *
 * @param event - El evento.
 * @param turn - El estado del turno.
 */
function handleStartEvent(event: ServerEvent, turn: TurnHandlers['turn']) {
  switch (event.type) {
    case 'greeting':
      beginTurn(turn)
      turn.setGreetCount((count) => count + 1)
      return
    case 'proactive':
      // Habla por su cuenta tras un vistazo.
      beginTurn(turn)
      return
    case 'heard':
      // Lo que se dijo con la voz entra al chat como si se hubiera escrito.
      beginTurn(turn)
      turn.setMessages((current) => addMessage(current, 'user', event.text, turn.newId))
      return
    case 'gesture_reaction':
      // Queda en el chat para que su respuesta tenga contexto y no se una a la anterior.
      turn.turnFinished.current = false
      turn.setPhase('thinking')
      turn.setMessages((current) => addGesture(current, event.gesture, turn.newId))
      return
    case 'interrupted':
      // Confirmación del corte: desde aquí todo pertenece al turno siguiente.
      turn.discarding.current = false
      return
  }
}

/**
 * Atiende lo que llena el chat y cierra el turno.
 *
 * @param event - El evento.
 * @param handlers - El estado del turno, la voz y las emociones.
 */
function handleContentEvent(event: ServerEvent, handlers: TurnHandlers) {
  const { turn } = handlers
  switch (event.type) {
    case 'email_done':
      // Un reporte termina minutos después de pedirlo, en medio de otra plática.
      turn.setMessages((current) => addMessage(current, 'nova', event.message, turn.newId))
      return
    case 'history':
      turn.setMessages((current) => loadHistory(current, event, turn.newId))
      return
    case 'emotion':
      handlers.receiveEmotion(event.components)
      return
    case 'token':
      turn.setMessages((current) => appendToken(current, event.text, turn.newId))
      return
    case 'error':
      turn.setError(event.message)
      turn.turnFinished.current = true
      finishIfDone(handlers)
      return
    case 'done':
      turn.turnFinished.current = true
      finishIfDone(handlers)
      return
  }
}

/**
 * Decide qué hace la interfaz con un evento del servidor.
 *
 * @param event - El evento.
 * @param reply - Responde por el mismo WebSocket.
 * @param handlers - Lo necesario para atenderlo.
 */
export function dispatchServerEvent(event: ServerEvent, reply: Reply, handlers: TurnHandlers) {
  // Lo del turno cortado se ignora hasta que el servidor confirme el corte.
  if (handlers.turn.discarding.current && TURN_EVENTS.has(event.type)) return
  switch (EVENT_GROUP[event.type]) {
    case 'view':
      handlers.handleViewEvent(event)
      return
    case 'device':
      handleDeviceEvent(event, reply, handlers)
      return
    case 'tool':
      handleToolEvent(event, handlers.turn)
      return
    case 'start':
      handleStartEvent(event, handlers.turn)
      return
    case 'content':
      handleContentEvent(event, handlers)
      return
  }
}
