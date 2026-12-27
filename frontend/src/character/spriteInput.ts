/** Lo que hace el usuario con Nova: el cursor que ella mira, y tomarla, arrastrarla o darle clic. */

import { CANVAS_SIZE, poke, showBack, startDance, startSpin, type NovaInput, type NovaState } from '@/character/novaState'

// Cuánto dura la sorpresa de un clic.
const POKE_SECONDS = 0.9
// Movimiento mínimo para que cuente como arrastre y no como un clic.
const DRAG_THRESHOLD_PX = 4

/** Funciones de la app de escritorio para mover la ventana; en el navegador no existen. */
export type DragBridge = {
  pauseWander?: (reason: string, paused: boolean) => void
  onPose?: (handler: (pose: string) => void) => () => void
  onTravel?: (handler: (vx: number, vy: number, headingX: number, headingY: number) => void) => () => void
  startDrag: (screenX: number, screenY: number) => void
  moveDrag: (screenX: number, screenY: number) => void
  endDrag: () => void
}

/** El puente con la app de escritorio, si Nova vive en su ventana flotante. */
export const dragBridge = (window as unknown as { novaDesktop?: DragBridge }).novaDesktop

/** Dónde se tomó a Nova y por dónde va el arrastre, en coordenadas de la pantalla. */
type Press = { x: number; y: number; moved: boolean; lastX: number; lastY: number; lastAt: number }

/** Sigue el cursor y el arrastre de Nova, y los traduce a lo que necesita la simulación. */
export class SpriteInput {
  /** Dónde está el cursor, en coordenadas del lienzo. */
  pointer: { x: number; y: number } | null = null
  /** Velocidad y estado del arrastre; en el navegador no hay ventana que mover. */
  readonly grab: NovaInput['grab'] = { held: false, vx: 0, vy: 0, heading: null }
  /** Hasta cuándo dura la sorpresa del último clic, en el reloj de `performance.now`. */
  pokedUntil = 0

  private press: Press | null = null
  private readonly element: HTMLCanvasElement
  private readonly state: NovaState
  private readonly stops: (() => void)[] = []

  /**
   * Empieza a escuchar el cursor, los clics y los avisos de la ventana flotante.
   *
   * @param element - Lienzo de Nova.
   * @param state - Estado de la animación, para que reaccione al clic o al pedirle un gesto.
   */
  constructor(element: HTMLCanvasElement, state: NovaState) {
    this.element = element
    this.state = state
    this.listen(window, 'pointermove', this.onPointerMove)
    this.listen(element, 'pointerdown', this.onPointerDown)
    this.listen(element, 'pointermove', this.onDragMove)
    this.listen(element, 'pointerup', this.onPointerUp)
    this.listen(element, 'pointercancel', this.onPointerUp)
    // Cuando se mueve sola, la velocidad de la ventana anima el cuerpo igual que al cargarla.
    const stopTravel = dragBridge?.onTravel?.((vx, vy, headingX, headingY) => {
      if (this.grab.held) return
      this.grab.vx = vx
      this.grab.vy = vy
      this.grab.heading = headingX || headingY ? { x: headingX, y: headingY } : null
    })
    // Los gestos que pide la ventana: dar una vuelta, enseñar la espalda o bailar.
    const stopPose = dragBridge?.onPose?.((pose) => {
      if (pose === 'spin') startSpin(state)
      if (pose === 'show_back') showBack(state)
      if (pose === 'dance') startDance(state)
    })
    if (stopTravel) this.stops.push(stopTravel)
    if (stopPose) this.stops.push(stopPose)
  }

  /** Deja de escuchar todo. */
  stop() {
    for (const stop of this.stops) stop()
  }

  /**
   * Escucha un evento y recuerda cómo dejar de hacerlo.
   *
   * @param target - Ventana o lienzo.
   * @param type - Evento del puntero.
   * @param handler - Lo que hace al recibirlo.
   */
  private listen(target: Window | HTMLElement, type: string, handler: (event: PointerEvent) => void) {
    const listener = handler as EventListener
    target.addEventListener(type, listener)
    this.stops.push(() => target.removeEventListener(type, listener))
  }

  /**
   * Registra la posición del cursor en coordenadas del lienzo.
   *
   * @param event - Movimiento del cursor.
   */
  private readonly onPointerMove = (event: PointerEvent) => {
    const rect = this.element.getBoundingClientRect()
    this.pointer = {
      x: ((event.clientX - rect.left) / rect.width) * CANVAS_SIZE,
      y: ((event.clientY - rect.top) / rect.height) * CANVAS_SIZE,
    }
  }

  /**
   * Al tomarla, se sigue al cursor aunque la ventana se mueva debajo de él.
   *
   * @param event - Clic sobre el lienzo.
   */
  private readonly onPointerDown = (event: PointerEvent) => {
    this.element.setPointerCapture(event.pointerId)
    this.press = { x: event.screenX, y: event.screenY, moved: false, lastX: event.screenX, lastY: event.screenY, lastAt: performance.now() }
    if (dragBridge) {
      dragBridge.startDrag(event.screenX, event.screenY)
      this.grab.held = true
      this.grab.heading = null
    }
  }

  /**
   * Mueve la ventana y calcula la velocidad, que anima el cuerpo.
   *
   * @param event - Movimiento con el botón presionado.
   */
  private readonly onDragMove = (event: PointerEvent) => {
    const press = this.press
    if (!press || !dragBridge) return
    const now = performance.now()
    const seconds = Math.max((now - press.lastAt) / 1000, 0.001)
    this.grab.vx = (event.screenX - press.lastX) / seconds
    this.grab.vy = (event.screenY - press.lastY) / seconds
    press.lastX = event.screenX
    press.lastY = event.screenY
    press.lastAt = now
    press.moved ||= Math.hypot(event.screenX - press.x, event.screenY - press.y) > DRAG_THRESHOLD_PX
    dragBridge.moveDrag(event.screenX, event.screenY)
  }

  /** Al soltarla termina el arrastre; si no se movió, fue un clic y solo se sorprende. */
  private readonly onPointerUp = () => {
    if (!this.press) return
    if (!this.press.moved) {
      this.pokedUntil = performance.now() + POKE_SECONDS * 1000
      poke(this.state)
    }
    this.press = null
    this.grab.held = false
    this.grab.vx = 0
    this.grab.vy = 0
    dragBridge?.endDrag()
  }
}
