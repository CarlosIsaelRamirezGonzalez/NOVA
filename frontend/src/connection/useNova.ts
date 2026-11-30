/**
 * Hook de conversación: junta la conexión, la voz, el chat, las emociones y el micrófono.
 *
 * Cada pieza vive en su archivo; aquí solo se decide qué hace la interfaz con cada evento del
 * servidor y qué le manda.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { runBrowserAction } from '../browser/actions'
import { takeOneShotPhoto } from '../camera/useCamera'
import type { Gesture } from '../camera/gestures'
import { useEmotionBlend } from '../character/useEmotionBlend'
import {
  addGesture,
  addMessage,
  appendToken,
  attachSources,
  loadHistory,
  markInterrupted,
  type Message,
} from '../chat/messages'
import { useListening } from '../listening/useListening'
import { VoicePlayer } from '../voice/VoicePlayer'
import { NovaConnection, type Reply } from './NovaConnection'
import {
  TURN_EVENTS,
  type Brain,
  type Capabilities,
  type ClientMessage,
  type Recall,
  type ServerEvent,
  type Usage,
  type VisualProfile,
} from './protocol'
import { IS_EXTENSION } from './server'
import type { Phase, WebSearchStage } from './turn'

/** Solo la ventana flotante del escritorio se mueve, aunque el pedido llegue a todas. */
const IS_WIDGET = new URLSearchParams(location.search).has('widget')

/** Lo que agrega la app de escritorio para mover la ventana; en el navegador no existe. */
type DesktopMover = { novaDesktop?: { moveTo: (place: string) => void } }

/**
 * Gestiona la conexión con el backend, la reproducción de la voz y el estado del chat.
 *
 * @param capturePhoto - Toma una foto; devuelve `null` si la cámara está apagada.
 * @param cameraOn - Si la cámara está encendida ahora; se le informa al modelo en cada mensaje.
 * @returns El estado de la conversación y las acciones para enviar mensajes y leer el volumen.
 */
export function useNova(capturePhoto: () => string | null, cameraOn: boolean) {
  const [connected, setConnected] = useState(false)
  const [phase, setPhase] = useState<Phase>('idle')
  const [messages, setMessages] = useState<Message[]>([])
  const [error, setError] = useState<string | null>(null)
  const [calmCount, setCalmCount] = useState(0)
  const [greetCount, setGreetCount] = useState(0)
  const [brain, setBrain] = useState<Brain | null>(null)
  const [recall, setRecall] = useState<Recall | null>(null)
  const [usage, setUsage] = useState<Usage | null>(null)
  const [visualProfile, setVisualProfile] = useState<VisualProfile | null>(null)
  // Hasta que el servidor lo diga, no se muestra nada que quizá no pueda hacer.
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)
  // La compu aparece al buscar y se queda mientras Nova te cuenta lo que encontró.
  const [webSearch, setWebSearch] = useState<WebSearchStage>('none')
  const [photoCount, setPhotoCount] = useState(0)
  const [isTakingPhoto, setIsTakingPhoto] = useState(false)
  const [interruptCount, setInterruptCount] = useState(0)
  const [photosRemaining, setPhotosRemaining] = useState<number | null>(null)
  // Lo que Nova quiere hacer en el navegador y necesita mi sí, mientras espera la respuesta.
  const [confirmation, setConfirmation] = useState<string | null>(null)
  const answerConfirmation = useRef<((accepted: boolean) => void) | null>(null)
  const { blend, receive: receiveEmotion, clear: clearEmotion } = useEmotionBlend()

  // Guarda lo último para usarlo dentro del WebSocket sin reconectarlo.
  const latestCapture = useRef(capturePhoto)
  const latestCameraOn = useRef(cameraOn)
  useEffect(() => {
    latestCapture.current = capturePhoto
    latestCameraOn.current = cameraOn
  })

  const connection = useRef<NovaConnection | null>(null)
  const nextId = useRef(0)
  const newId = useCallback(() => nextId.current++, [])
  // Si el servidor ya terminó el turno; Nova vuelve al reposo cuando además termina de sonar.
  const turnFinished = useRef(true)
  // Tras interrumpir, lo que siga llegando es del turno cortado hasta que el servidor confirme.
  const discarding = useRef(false)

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

  const listening = useListening({ send: post, unlockAudio, phase, cameraOn, connected })
  const { announce, setListenState } = listening

  // Vuelve al reposo cuando el servidor terminó y ya sonó todo el audio.
  const finishIfDone = useCallback(() => {
    if (turnFinished.current && voice.isSilent) {
      setPhase('idle')
      setWebSearch('none')
    }
  }, [voice])

  // Empieza un turno que no pedí escribiendo: me llamó, habló por su cuenta o dije algo en voz alta.
  const beginTurn = useCallback(() => {
    discarding.current = false
    turnFinished.current = false
    setPhase('thinking')
  }, [])

  // Toma la foto que pidió el servidor y la muestra en el chat, para que se vea qué recibió Nova.
  const answerPhoto = useCallback(
    async (event: Extract<ServerEvent, { type: 'photo_request' }>, reply: Reply) => {
      // Con la cámara apagada, se enciende solo para esta foto, y el punto rojo lo avisa.
      let dataUrl = latestCapture.current()
      if (!dataUrl) {
        setIsTakingPhoto(true)
        dataUrl = await takeOneShotPhoto()
        setIsTakingPhoto(false)
      }
      if (dataUrl) {
        const photo = dataUrl
        // Siempre hace su animación de tomar la foto, para que se note cada vez que mira.
        setPhotoCount((count) => count + 1)
        setPhotosRemaining(event.remaining - 1)
        // Un vistazo que da por su cuenta no llena el chat de fotos.
        if (!event.ambient) setMessages((current) => addMessage(current, 'photo', photo, newId))
      }
      reply({ type: 'photo', request_id: event.request_id, data_url: dataUrl })
    },
    [newId],
  )

  // Hace lo que pide el servidor en el navegador; lo que cuesta dinero espera a que yo diga que sí.
  const answerBrowserAction = useCallback(
    async (event: Extract<ServerEvent, { type: 'browser_action' }>, reply: Reply) => {
      const ask = (question: string) =>
        new Promise<boolean>((resolve) => {
          answerConfirmation.current = resolve
          setConfirmation(question)
        })
      const result = await runBrowserAction(event.action, ask)
      reply({ type: 'browser_result', request_id: event.request_id, ...result })
    },
    [],
  )

  // Decide qué hace la interfaz con cada evento del servidor.
  const handleEvent = useCallback(
    (event: ServerEvent, reply: Reply) => {
      // Lo del turno cortado se ignora hasta que el servidor confirme el corte.
      if (discarding.current && TURN_EVENTS.has(event.type)) return

      switch (event.type) {
        case 'capabilities':
          setCapabilities({ microphone: event.microphone, desktop: event.desktop, faces: event.faces })
          return
        case 'brain':
          setBrain({ memories: event.memories, links: event.links, mood: event.mood })
          return
        case 'recall':
          setRecall({ ids: event.memory_ids, at: performance.now() })
          return
        case 'usage':
          setUsage(event)
          return
        case 'visual_profile':
          setVisualProfile(event)
          return
        case 'move':
          if (IS_WIDGET) (window as unknown as DesktopMover).novaDesktop?.moveTo(event.place)
          return
        case 'listen_state':
          setListenState(event.state)
          if (event.state === 'hearing') voice.playWakeSound()
          return
        case 'greeting':
          beginTurn()
          setGreetCount((count) => count + 1)
          return
        case 'proactive':
          // Habla por su cuenta tras un vistazo.
          beginTurn()
          return
        case 'heard':
          // Lo que se dijo con la voz entra al chat como si se hubiera escrito.
          beginTurn()
          setMessages((current) => addMessage(current, 'user', event.text, newId))
          return
        case 'email_done':
          // Un reporte termina minutos después de pedirlo, en medio de otra plática.
          setMessages((current) => addMessage(current, 'nova', event.message, newId))
          return
        case 'interrupted':
          // Confirmación del corte: desde aquí todo pertenece al turno siguiente.
          discarding.current = false
          return
        case 'history':
          setMessages((current) => loadHistory(current, event, newId))
          return
        case 'gesture_reaction':
          // Queda en el chat para que su respuesta tenga contexto y no se una a la anterior.
          turnFinished.current = false
          setPhase('thinking')
          setMessages((current) => addGesture(current, event.gesture, newId))
          return
        case 'photo_request':
          void answerPhoto(event, reply)
          return
        case 'browser_action':
          void answerBrowserAction(event, reply)
          return
        case 'search_start':
          setWebSearch('searching')
          setMessages((current) => addMessage(current, 'search', event.query, newId))
          return
        case 'search_done':
          setWebSearch('reading')
          setMessages((current) => attachSources(current, event.sources))
          return
        case 'browse_start':
          setWebSearch('browsing')
          setMessages((current) => addMessage(current, 'browse', event.task, newId))
          return
        case 'write_start':
          setWebSearch('writing')
          return
        case 'browse_done':
        case 'write_done':
          setWebSearch('none')
          return
        case 'emotion':
          receiveEmotion(event.components)
          return
        case 'token':
          setMessages((current) => appendToken(current, event.text, newId))
          return
        case 'error':
          setError(event.message)
          turnFinished.current = true
          finishIfDone()
          return
        case 'done':
          turnFinished.current = true
          finishIfDone()
          return
        default: {
          // Si el servidor agrega un evento y aquí no se atiende, TypeScript lo marca.
          const unhandled: never = event
          return unhandled
        }
      }
    },
    [answerBrowserAction, answerPhoto, beginTurn, finishIfDone, newId, receiveEmotion, setListenState, voice],
  )

  // Mantiene el WebSocket abierto y se reconecta si se cae.
  useEffect(() => {
    const current = new NovaConnection({
      onOpen: () => {
        discarding.current = false
        setConnected(true)
        setError(null)
        announce()
      },
      onAudio: (bytes) => {
        if (!discarding.current) voice.enqueue(bytes)
      },
      onEvent: handleEvent,
      onClose: () => {
        setConnected(false)
        voice.stop()
        setWebSearch('none')
        turnFinished.current = true
        setPhase('idle')
        // Sin conexión, nadie espera la respuesta: lo pendiente cuenta como un no.
        answerConfirmation.current?.(false)
        answerConfirmation.current = null
        setConfirmation(null)
      },
    })
    connection.current = current
    current.start()
    return () => {
      current.dispose()
      voice.stop()
    }
  }, [announce, handleEvent, voice])

  // Envía un mensaje del usuario e inicia el turno.
  const send = useCallback(
    (text: string) => {
      if (!connection.current?.isOpen) return
      voice.unlock()
      setError(null)
      turnFinished.current = false
      setPhase('thinking')
      setMessages((current) => addMessage(current, 'user', text, newId))
      post({ type: 'chat', text, camera_on: latestCameraOn.current, browser_on: IS_EXTENSION })
    },
    [newId, post, voice],
  )

  // Responde si Nova puede seguir con algo que cuesta dinero en el navegador.
  const confirmBrowserAction = useCallback((accepted: boolean) => {
    answerConfirmation.current?.(accepted)
    answerConfirmation.current = null
    setConfirmation(null)
  }, [])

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
    discarding.current = true
    voice.cancel()
    setWebSearch('none')
    turnFinished.current = true
    setPhase('idle')
    setInterruptCount((count) => count + 1)
    // Marca en el chat hasta dónde alcanzó a llegar.
    setMessages(markInterrupted)
  }, [post, voice])

  // Pide calmar a Nova; la animación responde sin esperar al servidor.
  const calm = useCallback(() => {
    if (!post({ type: 'calm' })) return
    clearEmotion()
    setCalmCount((count) => count + 1)
  }, [clearEmotion, post])

  // Peticiones que no son conversación: se atienden aunque Nova esté respondiendo.
  const requestBrain = useCallback(() => post({ type: 'brain' }), [post])
  const requestUsage = useCallback(() => post({ type: 'usage' }), [post])
  const requestVisualProfile = useCallback(() => post({ type: 'visual_profile' }), [post])
  // Sin indicar cuál, borra todas las observaciones.
  const forgetVisual = useCallback(
    (observationId: number | null) => post({ type: 'forget_visual', observation_id: observationId }),
    [post],
  )
  const forgetFace = useCallback(() => post({ type: 'forget_face' }), [post])
  // El servidor responde con el cerebro actualizado.
  const forgetMemory = useCallback((memoryId: number) => post({ type: 'forget_memory', memory_id: memoryId }), [post])

  return {
    connected,
    phase,
    webSearch,
    blend,
    calmCount,
    greetCount,
    photoCount,
    isTakingPhoto,
    interruptCount,
    photosRemaining,
    messages,
    error,
    send,
    calm,
    interrupt,
    sendGesture,
    brain,
    recall,
    requestBrain,
    usage,
    requestUsage,
    visualProfile,
    requestVisualProfile,
    forgetVisual,
    forgetFace,
    listenEnabled: listening.listenEnabled,
    listenState: listening.listenState,
    toggleListening: listening.toggleListening,
    forgetMemory,
    unlockAudio,
    getLevel,
    capabilities,
    confirmation,
    confirmBrowserAction,
  }
}
