/** Las fases del paso que mueven a Nova: a dónde mira, cómo gira, cómo se desplaza, flota y parpadea. */

import { type NovaInput, type NovaState } from '@/character/state/types'
import { CANVAS_SIZE, HEAD_Y, MAX_YAW, SPIN_BODY_LAG, SPIN_SECONDS, WANDER_AFTER_SECONDS } from '@/character/state/constants'
import { approach, clamp, random, shortestTurn, yawForHeading } from '@/character/state/math'
import { type Acting, type StepContext } from '@/character/state/stepContext'

/**
 * Decide hacia dónde mira: la compu, pensar, el cuadro de texto o el cursor reciente.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param acting - Lo que suman las emociones.
 * @param context - Lo que decidieron las fases anteriores.
 * @returns Hacia dónde se desplaza, en pixeles; la atracción negativa la hace huir del cursor.
 */
export function lookAround(state: NovaState, input: NovaInput, acting: Acting, context: StepContext): number {
  const { dt, pointer } = input
  if (pointer && (pointer.x !== state.lastPointer?.x || pointer.y !== state.lastPointer?.y)) {
    state.sinceMoved = 0
    state.lastPointer = pointer
  } else {
    state.sinceMoved += dt
  }
  // Elige de vez en cuando un punto al que mirar cuando el cursor está quieto.
  if (Math.random() < dt * 0.45) {
    state.wanderX = random(-0.8, 0.8)
    state.wanderY = random(-0.45, 0.45)
  }
  const gaze = chooseGaze(state, input, context)
  state.lookX = approach(state.lookX, clamp(gaze.x + acting.gazeX, -1, 1), 14, dt)
  state.lookY = approach(state.lookY, gaze.y, 9, dt)
  return gaze.drift
}

/**
 * Elige el punto de la mirada según lo que pasa, de lo más a lo menos importante.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param context - Lo que decidieron las fases anteriores.
 * @returns La mirada, de -1 a 1 en cada eje, y hacia dónde se desplaza.
 */
function chooseGaze(state: NovaState, input: NovaInput, context: StepContext) {
  const { activity, pointer } = input
  const center = CANVAS_SIZE / 2
  if (context.held) {
    // Mira hacia donde la llevan.
    return { x: clamp(state.grabVx * 0.004, -1, 1), y: clamp(state.grabVy * 0.004, -1, 1), drift: 0 }
  }
  // Mareada los ojos ya dan vueltas; al girar o enseñar la espalda la mirada se queda quieta.
  if (context.dizziness > 0 || state.isSpinning || state.backTimer > 0) return { x: 0, y: 0, drift: 0 }
  // Mira a dónde va, también un momento antes de arrancar.
  if (input.grab.heading) return { x: input.grab.heading.x, y: input.grab.heading.y, drift: 0 }
  if (context.reading) {
    // Te cuenta lo que encontró: te mira y de vez en cuando vuelve a revisar la pantalla.
    const checksScreen = Math.sin(state.time * 0.9) > 0.55
    return { x: checksScreen ? Math.sin(state.time * 1.6) * 0.55 : 0, y: checksScreen ? 0.9 : 0, drift: 0 }
  }
  // Lee la pantalla de un lado a otro.
  if (context.searching) return { x: Math.sin(state.time * 1.6) * 0.55, y: 0.9, drift: 0 }
  if (activity === 'thinking') return { x: Math.sin(state.time * 1.1) * 0.75, y: -0.75, drift: 0 }
  if (input.lookAtInput) return { x: 0, y: 1, drift: 0 }
  if (pointer && state.sinceMoved < WANDER_AFTER_SECONDS) {
    return {
      x: clamp((pointer.x - (center + state.x)) / 34, -1, 1),
      y: clamp((pointer.y - (HEAD_Y + state.y)) / 40, -1, 1),
      drift: clamp((pointer.x - center) * 0.14 * state.pose.cursorAttraction, -10, 10),
    }
  }
  return { x: state.wanderX, y: state.wanderY, drift: 0 }
}

/**
 * Voltea el cuerpo según a dónde va; de vez en cuando se gira un poco solo por mirar algo.
 *
 * La cabeza llega primero y se pasa tantito; el cuerpo la sigue. Con la compu sigue de frente.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param context - Lo que decidieron las fases anteriores.
 */
export function turnAround(state: NovaState, input: NovaInput, context: StepContext) {
  const { dt } = input
  state.backTimer = Math.max(0, state.backTimer - dt)
  const heading = input.grab.heading
  const carriedYaw = context.held ? clamp(state.grabVx / 250, -1, 1) * MAX_YAW : 0
  const travelYaw = state.backTimer > 0 ? Math.PI : heading ? yawForHeading(heading.x, heading.y) : carriedYaw
  const frontFacing = 1 - state.typing
  // Al bailar voltea de un lado a otro, a la mitad del ritmo de los brincos.
  const danceTurn = context.isDancing ? Math.sin(context.beat * 0.5) * 0.75 : 0
  // Si va a algún lado ya está volteando hacia allá: sumarle la mirada le escondería la cara.
  const glance = heading ? 0 : state.lookX
  const dizzyTurn = Math.sin(state.time * 3.6 + 0.8) * 0.3 * context.dizziness
  const headGoal = (travelYaw + glance * 0.32 + danceTurn + dizzyTurn) * frontFacing
  const bodyGoal = (travelYaw * 0.9 + glance * 0.1 + danceTurn * 0.8) * frontFacing
  const headTurn = shortestTurn(state.faceYaw, headGoal)
  // Al cambiar de lado parpadea, como en los dibujos animados: oculta el giro y lo hace más vivo.
  if (Math.abs(headTurn) > 1.2 && state.blink <= 0) state.blink = 1
  state.faceYawVelocity += (70 * headTurn - 11 * state.faceYawVelocity) * dt
  state.faceYaw += state.faceYawVelocity * dt
  state.torsoYaw += shortestTurn(state.torsoYaw, bodyGoal) * (1 - Math.exp(-6 * dt))
  spin(state, input)
}

/**
 * La vuelta completa se suma al giro: la cabeza va adelante y el cuerpo la alcanza al final.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 */
export function spin(state: NovaState, input: NovaInput) {
  const { dt } = input
  if (state.isSpinning) {
    state.spin += ((Math.PI * 2) / SPIN_SECONDS) * dt
    if (input.reducedMotion || state.spin >= Math.PI * 2 + SPIN_BODY_LAG) {
      state.isSpinning = false
      state.spin = 0
    }
  }
  // Suaviza la vuelta: arranca y termina despacio.
  const spinEase = (angle: number) => Math.PI * 2 * (0.5 - 0.5 * Math.cos(Math.PI * clamp(angle / (Math.PI * 2), 0, 1)))
  state.headYaw = state.faceYaw + (state.isSpinning ? spinEase(state.spin) : 0)
  state.bodyYaw = state.torsoYaw + (state.isSpinning ? spinEase(state.spin - SPIN_BODY_LAG) : 0)
  state.flameYaw += shortestTurn(state.flameYaw, state.headYaw) * (1 - Math.exp(-11 * dt))
}

/**
 * Se desplaza con un resorte hacia su meta, y la cola reacciona tarde al movimiento.
 *
 * @param state - Estado de la animación.
 * @param driftGoal - Hacia dónde se desplaza, en pixeles.
 * @param motion - Multiplicador de movimiento.
 * @param dt - Segundos transcurridos.
 */
export function drift(state: NovaState, driftGoal: number, motion: number, dt: number) {
  const previousX = state.x
  state.xVelocity += (22 * (driftGoal * motion - state.x) - 8 * state.xVelocity) * dt
  state.x += state.xVelocity * dt
  const travel = dt > 0 ? (state.x - previousX) / dt : 0
  // La cola también se queda atrás al arrastrarla.
  const tailDrag = clamp(-state.grabVx * 0.012, -9, 9) * state.grabbed * motion
  const tailGoal = -travel * 0.45 + Math.sin(state.phase * 0.9) * 1.5 * motion + tailDrag
  state.tailSway = approach(state.tailSway, tailGoal, state.grabbed > 0.5 ? 12 : 5, dt)
}

/**
 * Calcula la altura (flotación, emoción, voz y el brinco del clic), el temblor del enojo y el
 * parpadeo, que llega a intervalos al azar para no parecer mecánica.
 *
 * @param state - Estado de la animación.
 * @param motion - Multiplicador de movimiento.
 * @param dt - Segundos transcurridos.
 */
export function floatAndBlink(state: NovaState, motion: number, dt: number) {
  const bob = Math.sin(state.phase * Math.PI * 0.6) * state.pose.bobHeight * motion
  state.y = state.pose.lift + bob + state.actY - state.level * 2 - state.jolt * 6
  state.shakeX = state.pose.shake > 0.05 ? Math.round(Math.sin(state.time * 47) * state.pose.shake * motion) : 0
  state.nextBlink -= dt
  if (state.nextBlink <= 0) {
    state.blink = 1
    state.nextBlink = random(2.2, 5.5)
  }
  state.blink = Math.max(0, state.blink - dt * 7)
}
