/** El bucle de la animación: a 30 cuadros por segundo, reacciona, simula y dibuja a Nova. */

import type { Activity, EmotionBlend } from '@/character/emotions'
import { CANVAS_SIZE, flinch, poke, soothe, startWave, stepNova, type NovaState } from '@/character/novaState'
import { PixelBuffer } from '@/character/pixelBuffer'
import { renderNova } from '@/character/renderNova'
import { dragBridge, type SpriteInput } from '@/character/spriteInput'

// Ritmo de animación y calibración de la voz.
const FRAME_SECONDS = 1 / 30
const MAX_STEP_SECONDS = 0.1
const SILENCE = 0.012
const SENSITIVITY = 5.5
const POKE_BLEND: EmotionBlend = [{ name: 'surprised', intensity: 1 }]
// Al cargarla se sorprende y le divierte; se le pasa al soltarla.
const GRAB_BLEND: EmotionBlend = [
  { name: 'surprised', intensity: 0.6 },
  { name: 'happy', intensity: 0.7 },
]

/** Lo que manda la interfaz en cada momento; el bucle lo lee sin tener que reiniciarse. */
export type SpriteProps = {
  blend: EmotionBlend
  activity: Activity
  lookAtInput: boolean
  calmCount: number
  greetCount: number
  photoCount: number
  interruptCount: number
  getFace: () => { x: number; y: number } | null
}

/** Cuántas veces se ha pedido cada reacción; al subir un contador, la reacción se lanza una vez. */
type Reactions = Pick<SpriteProps, 'calmCount' | 'greetCount' | 'photoCount' | 'interruptCount'>

/** Corre la animación de Nova en un lienzo hasta que se detiene. */
export class SpriteLoop {
  private readonly state: NovaState
  private readonly input: SpriteInput
  private readonly props: () => SpriteProps
  private readonly getLevel: () => number
  private readonly surface: { context: CanvasRenderingContext2D; container: HTMLElement }
  private readonly buffer = new PixelBuffer(CANVAS_SIZE)
  private readonly reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches
  private readonly handled: Reactions
  private frame = 0
  private last = performance.now()
  private pending = 0
  private wasBusy = false

  /**
   * Arranca el bucle.
   *
   * @param state - Estado de la animación.
   * @param input - El cursor y el arrastre.
   * @param props - Lee lo último que mandó la interfaz.
   * @param getLevel - Mide el volumen de la voz de Nova.
   * @param surface - Dónde se dibuja: el lienzo y la caja cuyo fondo toma el color de lo que siente.
   */
  constructor(
    state: NovaState,
    input: SpriteInput,
    props: () => SpriteProps,
    getLevel: () => number,
    surface: { context: CanvasRenderingContext2D; container: HTMLElement },
  ) {
    this.state = state
    this.input = input
    this.props = props
    this.getLevel = getLevel
    this.surface = surface
    const { calmCount, greetCount, photoCount, interruptCount } = props()
    this.handled = { calmCount, greetCount, photoCount, interruptCount }
    this.frame = requestAnimationFrame(this.tick)
  }

  /** Detiene el bucle. */
  stop() {
    cancelAnimationFrame(this.frame)
  }

  /**
   * Un cuadro: limita la animación a 30 por segundo, simula y dibuja.
   *
   * @param now - Momento del cuadro, en milisegundos.
   */
  private readonly tick = (now: number) => {
    this.frame = requestAnimationFrame(this.tick)
    this.pending += Math.min(MAX_STEP_SECONDS, (now - this.last) / 1000)
    this.last = now
    if (this.pending < FRAME_SECONDS) return
    const dt = this.pending
    this.pending = 0
    const current = this.props()
    this.react(current)
    this.step(current, dt, now)
    renderNova(this.buffer, this.state)
    // Sin movimientos nuevos, la velocidad cae a cero para que no se quede inclinada.
    this.input.grab.vx *= 0.8
    this.input.grab.vy *= 0.8
    this.paint()
  }

  /**
   * Lanza una vez cada reacción pedida desde el último cuadro.
   *
   * @param current - Lo último que mandó la interfaz.
   */
  private react(current: SpriteProps) {
    const { state, handled } = this
    // Al llamarla saluda con la mano; al pulsar Calmar se calma.
    if (current.greetCount !== handled.greetCount) {
      handled.greetCount = current.greetCount
      startWave(state)
    }
    if (current.calmCount !== handled.calmCount) {
      handled.calmCount = current.calmCount
      soothe(state)
    }
    // Al tomar una foto da un pequeño brinco, como un destello de cámara.
    if (current.photoCount !== handled.photoCount) {
      handled.photoCount = current.photoCount
      poke(state)
    }
    // Al interrumpirla se sobresalta.
    if (current.interruptCount !== handled.interruptCount) {
      handled.interruptCount = current.interruptCount
      flinch(state)
    }
  }

  /**
   * Avanza la simulación con lo que siente, lo que hace y lo que mira.
   *
   * @param current - Lo último que mandó la interfaz.
   * @param dt - Segundos desde el cuadro anterior.
   * @param now - Momento del cuadro, en milisegundos.
   */
  private step(current: SpriteProps, dt: number, now: number) {
    const { state, input } = this
    // Con la cámara encendida mira tu cara; el video se invierte como un espejo.
    const face = current.getFace()
    const gazeTarget = face ? { x: (1 - face.x) * CANVAS_SIZE, y: face.y * CANVAS_SIZE } : input.pointer
    stepNova(state, {
      dt,
      blend: input.grab.held ? GRAB_BLEND : now < input.pokedUntil ? POKE_BLEND : current.blend,
      // Si el cursor se detiene, ya no llegan eventos: la velocidad se apaga sola.
      grab: input.grab,
      // Con el ánimo real: la sorpresa de un clic o de cargarla no cuenta para bailar.
      excitement: Math.max(
        0,
        ...current.blend.filter((item) => item.name === 'happy' || item.name === 'surprised').map((item) => item.intensity),
      ),
      activity: current.activity,
      level: Math.min(1, Math.max(0, (this.getLevel() - SILENCE) * SENSITIVITY)),
      pointer: gazeTarget,
      lookAtInput: current.lookAtInput,
      reducedMotion: this.reducedMotion,
    })
    // Mientras baila o está mareada no se va paseando.
    const isBusy = state.dance >= 0 || state.dizzy > 0
    if (isBusy !== this.wasBusy) {
      this.wasBusy = isBusy
      dragBridge?.pauseWander?.('body', isBusy)
    }
  }

  /** Vuelca la imagen al lienzo; la luz del ambiente toma el color de lo que siente. */
  private paint() {
    const { state, surface } = this
    // Cuanto más siente, más se nota la luz.
    const [red, green, blue] = state.pose.ramp.mid.map(Math.round)
    const presence = 1 - state.feel.neutral
    const opacity = 0.07 + presence * 0.2 + state.level * 0.08
    surface.container.style.background = `radial-gradient(closest-side, rgba(${red},${green},${blue},${opacity.toFixed(3)}), transparent)`
    surface.context.putImageData(this.buffer.image, 0, 0)
  }
}
