/**
 * Hook de conversación: junta la conexión, la voz, el chat, las emociones y el micrófono.
 *
 * Cada pieza vive en su archivo: el estado del turno en `useTurnState`, las vistas en
 * `useServerViews` y qué hacer con cada evento en `turnEvents`. Aquí se conectan y se arman las
 * acciones que la interfaz le manda al servidor.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import type { Gesture } from '@/camera/gestures'
import { useEmotionBlend } from '@/character/useEmotionBlend'
import { useListening } from '@/listening/useListening'
import { VoicePlayer } from '@/voice/VoicePlayer'
import { NovaConnection, type Reply } from '@/connection/NovaConnection'
import type { ClientMessage, ServerEvent } from '@/connection/protocol'
import { IS_EXTENSION } from '@/connection/server'
import { dispatchServerEvent, type TurnHandlers } from '@/connection/turnEvents'
import { useServerViews } from '@/connection/useServerViews'
import { useTurnState } from '@/connection/useTurnState'

/**
 * Gestiona la conexión con el backend, la reproducción de la voz y el estado del chat.
 *
 * @param capturePhoto - Toma una foto; devuelve `null` si la cámara está apagada.
 * @param cameraOn - Si la cámara está encendida ahora; se le informa al modelo en cada mensaje.
 * @returns El estado de la conversación y las acciones para enviar mensajes y leer el volumen.
 */
export function useNova(capturePhoto: () => string | null, cameraOn: boolean) {
  const turn = useTurnState()
  const { setPhase, setWebSearch, turnFinished, discarding } = turn
  const { blend, receive: receiveEmotion, clear: clearEmotion } = useEmotionBlend()
  const connection = useRef<NovaConnection | null>(null)

  // El linter cree que el ref se lee al renderizar; se lee cuando termina de sonar el audio.
  const [voice] = useState(
    // oxlint-disable-next-line react/refs
    () =>
      new VoicePlayer({
        onStart: () => setPhase('speaking'),
        onDrained: () => {
          if (!turnFinished.current) return
          setPhase('idle')
          setWebSearch('none')
        },
      }),
  )
  const unlockAudio = useCallback(() => voice.unlock(), [voice])
  const getLevel = useCallback(() => voice.level(), [voice])
  const post = useCallback((message: ClientMessage) => connection.current?.send(message) ?? false, [])
  const views = useServerViews(post)
  const listening = useListening({ send: post, unlockAudio, phase: turn.phase, cameraOn, connected: turn.connected })

  // Guarda lo último para usarlo dentro del WebSocket sin reconectarlo.
  const latestCameraOn = useRef(cameraOn)
  const handlers = useRef<TurnHandlers | null>(null)
  useEffect(() => {
    latestCameraOn.current = cameraOn
    handlers.current = {
      turn, voice, capturePhoto, handleViewEvent: views.handleViewEvent, receiveEmotion, setListenState: listening.setListenState,
    }
  })
  const handleEvent = useCallback((event: ServerEvent, reply: Reply) => {
    if (handlers.current) dispatchServerEvent(event, reply, handlers.current)
  }, [])

  // Mantiene el WebSocket abierto y se reconecta si se cae.
  const { announce } = listening
  const { connectionOpened, connectionClosed, startUserTurn, cutTurn, setCalmCount } = turn
  useEffect(() => {
    const current = new NovaConnection({
      onOpen: () => {
        connectionOpened()
        announce()
      },
      onAudio: (bytes) => {
        if (!discarding.current) voice.enqueue(bytes)
      },
      onEvent: handleEvent,
      onClose: () => {
        voice.stop()
        connectionClosed()
      },
    })
    connection.current = current
    current.start()
    return () => {
      current.dispose()
      voice.stop()
    }
  }, [announce, handleEvent, voice, discarding, connectionOpened, connectionClosed])

  // Envía un mensaje del usuario e inicia el turno.
  const send = useCallback(
    (text: string) => {
      if (!connection.current?.isOpen) return
      voice.unlock()
      startUserTurn(text)
      post({ type: 'chat', text, camera_on: latestCameraOn.current, browser_on: IS_EXTENSION })
    },
    [post, voice, startUserTurn],
  )

  // Avisa de un gesto; Nova reacciona por su cuenta. Si está ocupada, el servidor lo ignora.
  const sendGesture = useCallback(
    (gesture: Gesture) => {
      if (!connection.current?.isOpen) return
      voice.unlock()
      post({ type: 'gesture', name: gesture })
    },
    [post, voice],
  )

  // Corta a Nova: la voz se detiene al instante, sin esperar al servidor.
  const interrupt = useCallback(() => {
    if (!post({ type: 'interrupt' })) return
    voice.cancel()
    cutTurn()
  }, [post, voice, cutTurn])

  // Pide calmar a Nova; la animación responde sin esperar al servidor.
  const calm = useCallback(() => {
    if (!post({ type: 'calm' })) return
    clearEmotion()
    setCalmCount((count) => count + 1)
  }, [clearEmotion, post, setCalmCount])

  return {
    connected: turn.connected, phase: turn.phase, webSearch: turn.webSearch, blend, messages: turn.messages, error: turn.error,
    calmCount: turn.calmCount, greetCount: turn.greetCount, photoCount: turn.photoCount, interruptCount: turn.interruptCount,
    isTakingPhoto: turn.isTakingPhoto, photosRemaining: turn.photosRemaining, confirmation: turn.confirmation,
    brain: views.brain, recall: views.recall, usage: views.usage, visualProfile: views.visualProfile, capabilities: views.capabilities,
    requestBrain: views.requestBrain, requestUsage: views.requestUsage, requestVisualProfile: views.requestVisualProfile,
    forgetVisual: views.forgetVisual, forgetFace: views.forgetFace, forgetMemory: views.forgetMemory,
    listenEnabled: listening.listenEnabled, listenState: listening.listenState, toggleListening: listening.toggleListening,
    send, calm, interrupt, sendGesture, unlockAudio, getLevel, confirmBrowserAction: turn.answerBrowser,
  }
}
