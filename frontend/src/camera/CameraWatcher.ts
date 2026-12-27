/** Lo que mira la cámara en el equipo: la cara, la sonrisa y los gestos de la mano. */

import type { FaceLandmarker, HandLandmarker } from '@mediapipe/tasks-vision'
import type { RefObject } from 'react'
import { detectGesture, type Gesture } from '@/camera/gestures'

// Cara y manos se analizan por turnos, para no cargar demasiado el equipo.
const DETECTION_INTERVAL_MS = 150
// Cara y manos van por turnos: cada lectura de manos toma unos 300 ms, así que esto es casi 1 s.
const GESTURE_HOLD_READINGS = 3
const NOSE_LANDMARK = 1
const SMILE_THRESHOLD = 0.45
const ABSENT_AFTER_MS = 3000
const LONELY_AFTER_MS = 15000
const GREETING_MS = 3000

/** Posición de la cara en la imagen, de 0 a 1. */
export type FacePosition = {
  x: number
  y: number
}

/** Lo que observa la detección local, sin que ninguna imagen salga del equipo. */
export type Observation = {
  smiling: boolean
  greeting: boolean
  lonely: boolean
}

/** A quién avisa el vigilante de lo que ve. */
export type WatcherCallbacks = {
  onGesture: (gesture: Gesture) => void
  onFace: (position: FacePosition | null) => void
  onObservation: (observation: Observation) => void
}

/**
 * Crea los detectores; la librería se carga solo si se enciende la cámara.
 *
 * @returns El detector de caras y el de manos; cada uno puede faltar si no logró cargar.
 */
async function createDetectors() {
  const { FaceLandmarker, FilesetResolver, HandLandmarker } = await import('@mediapipe/tasks-vision')
  const fileset = await FilesetResolver.forVisionTasks('/mediapipe/wasm')
  const [face, hand] = await Promise.allSettled([
    FaceLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: '/models/face_landmarker.task', delegate: 'GPU' },
      runningMode: 'VIDEO',
      numFaces: 1,
      outputFaceBlendshapes: true,
    }),
    HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: '/models/hand_landmarker.task', delegate: 'GPU' },
      runningMode: 'VIDEO',
      numHands: 2,
    }),
  ])

  if (face.status === 'rejected') console.error('No se pudo iniciar la detección de cara', face.reason)
  if (hand.status === 'rejected') console.error('No se pudo iniciar la detección de manos', hand.reason)
  return {
    face: face.status === 'fulfilled' ? face.value : null,
    hand: hand.status === 'fulfilled' ? hand.value : null,
  }
}

/** Analiza el video varias veces por segundo mientras la cámara está encendida. */
export class CameraWatcher {
  private readonly video: RefObject<HTMLVideoElement | null>
  private readonly callbacks: WatcherCallbacks
  private faceDetector: FaceLandmarker | null = null
  private handDetector: HandLandmarker | null = null
  private stopped = false
  private timer: ReturnType<typeof setInterval> | undefined
  private tick = 0
  // El gesto que se está sosteniendo, cuántas lecturas lleva y si ya se avisó.
  private heldGesture: Gesture | null = null
  private heldReadings = 0
  private gestureReported = false
  // Cuándo se vio la cara por última vez, si venía de una ausencia y hasta cuándo saluda.
  private lastSeen = performance.now()
  private wasAbsent = true
  private greetingUntil = 0

  /**
   * Prepara el vigilante; no analiza nada hasta llamar a `start`.
   *
   * @param video - Elemento de video de la cámara.
   * @param callbacks - A quién avisar de gestos, de la cara y de lo observado.
   */
  constructor(video: RefObject<HTMLVideoElement | null>, callbacks: WatcherCallbacks) {
    this.video = video
    this.callbacks = callbacks
  }

  /** Carga los detectores y empieza a analizar; si falla, la cámara sigue sirviendo para fotos. */
  start(): void {
    createDetectors()
      .then((created) => {
        if (this.stopped) {
          created.face?.close()
          created.hand?.close()
          return
        }
        this.faceDetector = created.face
        this.handDetector = created.hand
        this.timer = setInterval(() => this.detect(), DETECTION_INTERVAL_MS)
      })
      .catch((cause) => {
        console.error('No se pudo iniciar la detección', cause)
      })
  }

  /** Deja de analizar y libera los detectores. */
  stop(): void {
    this.stopped = true
    clearInterval(this.timer)
    this.faceDetector?.close()
    this.handDetector?.close()
  }

  /** Analiza por turnos la cara y las manos. */
  private detect(): void {
    const element = this.video.current
    if (!element || element.readyState < 2) return
    this.tick += 1
    if (this.tick % 2 === 0) this.detectHands(element, performance.now())
    else this.detectFace(element, performance.now())
  }

  /**
   * Busca gestos en el cuadro actual y avisa cuando uno se sostiene.
   *
   * @param element - Video de la cámara.
   * @param now - Marca de tiempo del cuadro.
   */
  private detectHands(element: HTMLVideoElement, now: number): void {
    if (!this.handDetector) return
    const hands = this.handDetector.detectForVideo(element, now).landmarks
    const gesture = hands.map(detectGesture).find(Boolean) ?? null

    // Exige que se sostenga un momento: un cuadro suelto puede ser un movimiento cualquiera.
    this.heldReadings = gesture === this.heldGesture ? this.heldReadings + 1 : 1
    if (gesture !== this.heldGesture) this.gestureReported = false
    this.heldGesture = gesture

    // Avisa una sola vez por gesto, aunque sigas sosteniéndolo.
    if (gesture && this.heldReadings >= GESTURE_HOLD_READINGS && !this.gestureReported) {
      this.gestureReported = true
      this.callbacks.onGesture(gesture)
    }
  }

  /**
   * Analiza la cara en el cuadro actual y actualiza lo observado.
   *
   * @param element - Video de la cámara.
   * @param now - Marca de tiempo del cuadro.
   */
  private detectFace(element: HTMLVideoElement, now: number): void {
    if (!this.faceDetector) return
    const result = this.faceDetector.detectForVideo(element, now)
    const landmarks = result.faceLandmarks[0]

    // Guarda dónde está la cara y si acaba de llegar después de una ausencia.
    if (landmarks) {
      const nose = landmarks[NOSE_LANDMARK]
      this.callbacks.onFace({ x: nose.x, y: nose.y })
      if (this.wasAbsent) this.greetingUntil = now + GREETING_MS
      this.wasAbsent = false
      this.lastSeen = now
    } else if (now - this.lastSeen > ABSENT_AFTER_MS) {
      this.callbacks.onFace(null)
      this.wasAbsent = true
    }

    // La sonrisa es el promedio de ambas comisuras.
    const categories = result.faceBlendshapes[0]?.categories ?? []
    const smile = categories
      .filter((item) => item.categoryName === 'mouthSmileLeft' || item.categoryName === 'mouthSmileRight')
      .reduce((sum, item) => sum + item.score / 2, 0)

    this.callbacks.onObservation({
      smiling: smile > SMILE_THRESHOLD,
      greeting: now < this.greetingUntil,
      lonely: now - this.lastSeen > LONELY_AFTER_MS,
    })
  }
}
