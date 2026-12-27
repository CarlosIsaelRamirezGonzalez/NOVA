/** Hook de la cámara: enciende el video, toma fotos y detecta la cara en el equipo. */

import { useCallback, useEffect, useRef, useState, type RefObject } from 'react'
import type { EmotionBlend } from '@/character/emotions'
import { CameraWatcher, type FacePosition, type Observation } from '@/camera/CameraWatcher'
import type { Gesture } from '@/camera/gestures'

export type { FacePosition } from '@/camera/CameraWatcher'

/** Tiempo para que la cámara ajuste la luz: la primera imagen suele salir oscura. */
const ONE_SHOT_SETTLE_MS = 900
const PHOTO_WIDTH = 640
const PHOTO_HEIGHT = 480
const PHOTO_QUALITY = 0.8
const PERMISSION_STUCK_MS = 15000

const PERMISSION_PROMPT_MESSAGE =
  'Chrome está pidiendo permiso. Busca el aviso junto a la barra de direcciones y pulsa Permitir.'
const PERMISSION_STUCK_MESSAGE =
  'Chrome no ha recibido respuesta. Pulsa el icono a la izquierda de la dirección, permite la cámara y recarga la página. Si no aparece nada, activa Chrome en Ajustes del Sistema > Privacidad y seguridad > Cámara y reinícialo.'

const NO_OBSERVATION: Observation = { smiling: false, greeting: false, lonely: false }

/**
 * Traduce lo observado en una reacción instintiva de Nova.
 *
 * @param observation - Lo que detectó la cámara.
 * @returns Las emociones que provoca; no se envían al modelo.
 */
function reflexFor(observation: Observation): EmotionBlend {
  if (observation.greeting) return [{ name: 'happy', intensity: 0.6 }]
  if (observation.smiling) return [{ name: 'happy', intensity: 0.45 }]
  if (observation.lonely) return [{ name: 'curious', intensity: 0.3 }]
  return []
}

/**
 * Explica por qué no se pudo encender la cámara.
 *
 * @param cause - Error que devolvió el navegador.
 * @returns El mensaje para el usuario.
 */
function describeCameraError(cause: unknown): string {
  const name = cause instanceof DOMException ? cause.name : ''
  const message = cause instanceof DOMException ? cause.message : ''

  // macOS le niega la cámara a Chrome, aunque la página tenga permiso.
  if (name === 'NotAllowedError' && message.includes('system')) {
    return 'macOS está bloqueando la cámara. Activa Chrome en Ajustes del Sistema > Privacidad y seguridad > Cámara y reinícialo.'
  }
  if (name === 'NotAllowedError') {
    return 'Chrome bloqueó la cámara. Pulsa el icono a la izquierda de la dirección, permítela y recarga la página.'
  }
  if (name === 'NotFoundError') return 'No se encontró ninguna cámara en este equipo.'
  if (name === 'NotReadableError') {
    return 'La cámara está ocupada. Cierra otras aplicaciones que la estén usando, como Zoom o FaceTime.'
  }
  return 'No pude encender la cámara. Recarga la página e inténtalo otra vez.'
}

/**
 * Gestiona la cámara del navegador. Está apagada hasta que el usuario la enciende.
 *
 * @param video - Elemento de video donde se muestra lo que ve la cámara.
 * @param onGesture - Recibe cada gesto sostenido de la mano; apunta a la función actual.
 * @returns El estado de la cámara, la reacción instintiva y las acciones disponibles.
 */
export function useCamera(
  video: RefObject<HTMLVideoElement | null>,
  onGesture: RefObject<(gesture: Gesture) => void>,
) {
  const [active, setActive] = useState(false)
  const [waitingForPermission, setWaitingForPermission] = useState(false)
  const [cameraError, setCameraError] = useState<string | null>(null)
  const [observation, setObservation] = useState<Observation>(NO_OBSERVATION)
  const stream = useRef<MediaStream | null>(null)
  const requesting = useRef(false)
  const face = useRef<FacePosition | null>(null)
  const canvas = useRef<HTMLCanvasElement | null>(null)

  // Apaga la cámara y olvida lo observado.
  const stop = useCallback(() => {
    stream.current?.getTracks().forEach((track) => track.stop())
    stream.current = null
    face.current = null
    setActive(false)
    setObservation(NO_OBSERVATION)
  }, [])

  // Enciende o apaga la cámara; el navegador pide permiso la primera vez.
  const toggle = useCallback(async () => {
    // Mientras el navegador espera tu respuesta, otro clic solo acumularía pedidos.
    if (requesting.current) return

    if (stream.current) {
      stop()
      return
    }

    requesting.current = true
    setWaitingForPermission(true)
    setCameraError(PERMISSION_PROMPT_MESSAGE)

    // Si nadie responde, el pedido queda colgado sin error: aquí se explica qué revisar.
    const timer = setTimeout(() => setCameraError(PERMISSION_STUCK_MESSAGE), PERMISSION_STUCK_MS)

    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        video: { width: PHOTO_WIDTH, height: PHOTO_HEIGHT, facingMode: 'user' },
        audio: false,
      })
      setCameraError(null)
      setActive(true)
    } catch (cause) {
      console.error('No se pudo encender la cámara', cause)
      setCameraError(describeCameraError(cause))
    } finally {
      clearTimeout(timer)
      requesting.current = false
      setWaitingForPermission(false)
    }
  }, [stop])

  // Conecta el video cuando aparece en pantalla.
  useEffect(() => {
    if (active && video.current && stream.current) {
      video.current.srcObject = stream.current
    }
  }, [active, video])

  // Detecta la cara varias veces por segundo mientras la cámara está encendida.
  useEffect(() => {
    if (!active) return
    const watcher = new CameraWatcher(video, {
      onGesture: (gesture) => onGesture.current(gesture),
      onFace: (position) => {
        face.current = position
      },
      // Solo actualiza React si algo cambió, para no repintar cinco veces por segundo.
      onObservation: (next) =>
        setObservation((current) =>
          current.smiling === next.smiling && current.greeting === next.greeting && current.lonely === next.lonely
            ? current
            : next,
        ),
    })
    watcher.start()
    return () => watcher.stop()
  }, [active, video, onGesture])

  // Apaga la cámara al salir de la página.
  useEffect(() => stop, [stop])

  /**
   * Toma una foto del video actual.
   *
   * @returns La foto en JPEG como data URL, o `null` si la cámara está apagada.
   */
  const capture = useCallback((): string | null => {
    const element = video.current
    if (!stream.current || !element || element.readyState < 2) return null

    canvas.current ??= document.createElement('canvas')
    canvas.current.width = PHOTO_WIDTH
    canvas.current.height = PHOTO_HEIGHT
    canvas.current.getContext('2d')?.drawImage(element, 0, 0, PHOTO_WIDTH, PHOTO_HEIGHT)
    return canvas.current.toDataURL('image/jpeg', PHOTO_QUALITY)
  }, [video])

  /**
   * Lee la posición actual de la cara.
   *
   * @returns La posición, o `null` si no hay ninguna cara.
   */
  const getFace = useCallback(() => face.current, [])

  return { active, waitingForPermission, cameraError, reflex: reflexFor(observation), toggle, capture, getFace }
}

/**
 * Enciende la cámara solo para tomar una foto y la apaga de inmediato. El video nunca se muestra.
 *
 * @returns La foto en JPEG como data URL, o `null` si no se pudo encender.
 */
export async function takeOneShotPhoto(): Promise<string | null> {
  const bridge = (window as unknown as { novaDesktop?: { requestCamera?: () => Promise<boolean> } }).novaDesktop
  let stream: MediaStream | null = null
  const element = document.createElement('video')
  try {
    if (bridge?.requestCamera && !(await bridge.requestCamera())) return null
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: PHOTO_WIDTH, height: PHOTO_HEIGHT, facingMode: 'user' },
      audio: false,
    })
    element.muted = true
    element.playsInline = true
    element.srcObject = stream
    await element.play()
    await new Promise((resolve) => setTimeout(resolve, ONE_SHOT_SETTLE_MS))

    const canvas = document.createElement('canvas')
    canvas.width = PHOTO_WIDTH
    canvas.height = PHOTO_HEIGHT
    canvas.getContext('2d')?.drawImage(element, 0, 0, PHOTO_WIDTH, PHOTO_HEIGHT)
    return canvas.toDataURL('image/jpeg', PHOTO_QUALITY)
  } catch (cause) {
    console.error('No se pudo tomar la foto', cause)
    return null
  } finally {
    // Pase lo que pase, la cámara no se queda encendida.
    stream?.getTracks().forEach((track) => track.stop())
    element.srcObject = null
  }
}
