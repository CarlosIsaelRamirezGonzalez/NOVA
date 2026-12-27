/** Un paso de la simulación, en fases que corren siempre en el mismo orden. */

import { blendWeights, EMOTIONS, dominantEmotion, NUMERIC_POSE_KEYS, type Pose } from '@/character/emotions'
import { mix } from '@/character/pixelBuffer'
import { blendRamp, performEmotions, targetPose } from '@/character/state/pose'
import { type NovaInput, type NovaState } from '@/character/state/types'
import { poke, startSpin, trackShaking } from '@/character/state/gestures'
import { APPEAR_SECONDS, CANVAS_SIZE, DANCE_BEAT, DANCE_JUMP, DANCE_SECONDS, DANCE_SPIN_AT, DANCE_THRESHOLD, HEAD_Y, NOTE_COLORS, WAVE_ARM } from '@/character/state/constants'
import { approach, clamp, random } from '@/character/state/math'
import { emit } from '@/character/state/particles'
import { type Acting, type StepContext } from '@/character/state/stepContext'
import { drift, floatAndBlink, lookAround, turnAround } from '@/character/state/motion'
import { emitParticles } from '@/character/state/emission'

/**
 * Avanza la simulación un paso: pose, brazos, mirada, flotación y partículas.
 *
 * Cada fase corre en el mismo orden de siempre: el azar se consume en ese orden.
 *
 * @param state - Estado de la animación; se modifica directamente.
 * @param input - Datos del paso actual.
 */
export function stepNova(state: NovaState, input: NovaInput) {
  const { dt } = input
  const motion = input.reducedMotion ? 0.25 : 1
  const { dizziness, isDancing } = updateDance(state, input)
  const pose = targetPose({ ...input, isDancing })
  // Mareada: los brazos le cuelgan y las llamas se le caen un poco.
  const target =
    dizziness > 0 && !input.grab.held
      ? { ...pose, armLeft: 0.25, armRight: 0.25, hairDroop: Math.max(pose.hairDroop, 0.3), bobHeight: 0 }
      : pose
  followEmotion(state, input, target)
  const acting = performEmotions(state, dt, motion)
  const held = followGrab(state, input, motion)
  const beat = moveWithFeeling(state, dt, isDancing, dizziness, motion)
  const typing = followTyping(state, input, motion)
  const context: StepContext = { motion, dizziness, isDancing, beat, held, ...typing, speed: 0 }
  context.speed = moveArms(state, input, target, acting, context)
  const driftGoal = lookAround(state, input, acting, context)
  turnAround(state, input, context)
  drift(state, driftGoal, motion, dt)
  floatAndBlink(state, motion, dt)
  emitParticles(state, input, context)
  // Mueve las partículas y retira las que agotaron su vida.
  state.particles = state.particles.filter((particle) => {
    particle.life -= dt
    particle.x += particle.vx * dt
    particle.y += particle.vy * dt
    return particle.life > 0
  })
}

/**
 * Decide si baila: cuando algo la emociona de golpe mientras te responde.
 *
 * No baila por el ánimo que ya traía al abrir la app, ni mientras la cargan, usa la compu o está
 * mareada.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @returns Qué tan mareada está y si está bailando.
 */
function updateDance(state: NovaState, input: NovaInput) {
  const { dt, activity } = input
  trackShaking(state, input.grab, dt)
  const dizziness = Math.min(1, state.dizzy)
  const jumped = input.excitement >= DANCE_THRESHOLD && input.excitement - state.lastExcitement >= DANCE_JUMP
  const isReplying = activity === 'thinking' || activity === 'speaking'
  state.lastExcitement = input.excitement
  if (jumped && isReplying && !input.grab.held && state.dance < 0 && !input.reducedMotion) {
    state.dance = 0
    state.jolt = 1
  }
  const wasBeforeSpin = state.dance >= 0 && state.dance < DANCE_SPIN_AT
  if (state.dance >= 0) state.dance += dt
  if (state.dance >= DANCE_SECONDS || input.grab.held) state.dance = -1
  if (wasBeforeSpin && state.dance >= DANCE_SPIN_AT) startSpin(state)
  // Mareada no está para bailes.
  if (dizziness > 0) state.dance = -1
  return { dizziness, isDancing: state.dance >= 0 }
}

/**
 * Lleva el ánimo, la pose y los colores poco a poco hacia la emoción actual.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param target - Pose a la que va.
 */
function followEmotion(state: NovaState, input: NovaInput, target: Pose) {
  const { dt, level } = input
  // Actualiza los relojes, la aparición y el volumen suavizado de la voz.
  state.time += dt
  state.emotion = dominantEmotion(input.blend)

  // Suaviza el peso de cada emoción para que los gestos entren y salgan poco a poco.
  const weights = blendWeights(input.blend)
  for (const name of EMOTIONS) {
    const goal = weights.find((item) => item.name === name)?.intensity ?? 0
    state.feel[name] = approach(state.feel[name], goal, 6, dt)
  }
  state.appear = Math.min(1, state.appear + dt / APPEAR_SECONDS)
  state.level = approach(state.level, level, level > state.level ? 28 : 11, dt)
  state.jolt = Math.max(0, state.jolt - dt * 2.5)

  // Lleva la pose y los colores gradualmente hacia la emoción actual.
  for (const key of NUMERIC_POSE_KEYS) {
    state.pose[key] = approach(state.pose[key], target[key], 5.5, dt)
  }
  const colorStep = 1 - Math.exp(-4 * dt)
  state.pose.ramp = blendRamp(state.pose.ramp, target.ramp, colorStep)
  state.pose.eyeOuter = mix(state.pose.eyeOuter, target.eyeOuter, colorStep)
  state.pose.eyeInner = mix(state.pose.eyeInner, target.eyeInner, colorStep)

  // Avanza los ciclos de flotación y de llamas; la voz aviva las llamas.
  state.phase += dt * state.pose.bobSpeed
  state.hairPhase += dt * state.pose.hairSpeed * (1 + state.level * 0.8)
}

/**
 * Al cargarla, el cuerpo se queda atrás del movimiento, y al soltarla cae con un rebote.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param motion - Multiplicador de movimiento.
 * @returns Si la están cargando.
 */
function followGrab(state: NovaState, input: NovaInput, motion: number): boolean {
  const { dt } = input
  const held = input.grab.held
  // Al ir de un lado a otro por su cuenta vuela: casi como cargada, con el portal apagado.
  const isFlying = !held && Math.hypot(input.grab.vx, input.grab.vy) > 20
  state.grabbed = approach(state.grabbed, held ? 1 : isFlying ? 0.7 : 0, held ? 14 : 7, dt)
  state.grabVx = approach(state.grabVx, input.grab.vx, 10, dt)
  state.grabVy = approach(state.grabVy, input.grab.vy, 10, dt)
  if (state.wasHeld && !held && !input.reducedMotion) poke(state)
  state.wasHeld = held
  state.actX += clamp(-state.grabVx * 0.012, -13, 13) * motion
  state.actY += clamp(-state.grabVy * 0.01, -9, 9) * motion
  state.bodyStretch += state.grabbed * (0.13 + Math.abs(state.grabVy) * 0.00012) * motion
  return held
}

/**
 * Se tambalea si está mareada, y si baila se mece, brinca en cada golpe y suelta notas.
 *
 * @param state - Estado de la animación.
 * @param dt - Segundos transcurridos.
 * @param isDancing - Si está bailando.
 * @param dizziness - Qué tan mareada está, de 0 a 1.
 * @param motion - Multiplicador de movimiento.
 * @returns El ritmo del baile, que siguen los brazos y el giro; 0 si no baila.
 */
function moveWithFeeling(state: NovaState, dt: number, isDancing: boolean, dizziness: number, motion: number): number {
  // Mareada: se tambalea en círculos, cada vez menos conforme se le pasa.
  if (dizziness > 0) {
    state.actX += Math.sin(state.time * 3.6) * 6 * dizziness * motion
    state.actY += Math.cos(state.time * 7.2) * 2.5 * dizziness * motion
  }

  // El baile: se mece de lado a lado, brinca en cada golpe y se estira al subir.
  const beat = isDancing ? state.dance * DANCE_BEAT : 0
  const danceHop = isDancing ? Math.abs(Math.sin(beat)) : 0
  if (isDancing) {
    state.actX += Math.sin(beat) * 9
    state.actY -= danceHop * 7
    state.bodyStretch += (danceHop - 0.4) * 0.16
    // Las notas salen al ritmo, a los lados de las llamas.
    if (Math.random() < dt * 5) {
      const side = Math.random() < 0.5 ? -1 : 1
      emit(state, {
        kind: 'note',
        x: CANVAS_SIZE / 2 + state.x + side * random(28, 44),
        y: HEAD_Y + state.y - random(6, 30),
        vx: side * random(2, 8),
        vy: random(-20, -10),
        life: random(0.8, 1.3),
        color: NOTE_COLORS[Math.floor(Math.random() * NOTE_COLORS.length)],
      })
    }
  }
  return beat
}

/**
 * La compu aparece poco a poco, y cada mano teclea a su propio ritmo para no verse mecánica.
 *
 * Escribir en otra app o usar el navegador se ve igual que buscar: Nova teclea en su compu.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param motion - Multiplicador de movimiento.
 * @returns Si está tecleando y si está leyendo lo que encontró.
 */
function followTyping(state: NovaState, input: NovaInput, motion: number) {
  const { dt, activity } = input
  const searching = activity === 'searching' || activity === 'writing' || activity === 'browsing'
  const reading = activity === 'reading'
  state.typing = approach(state.typing, searching || reading ? 1 : 0, 5, dt)
  state.keying = approach(state.keying, searching ? 1 : 0, 8, dt)
  state.reachLeft = Math.max(0, Math.sin(state.time * 19)) * 5 * state.keying * motion
  state.reachRight = Math.max(0, Math.sin(state.time * 23 + 1.7)) * 5 * state.keying * motion
  return { searching, reading }
}

/**
 * Mueve los brazos con resorte: se pasan un poco y vuelven, lo que les quita rigidez.
 *
 * Mientras la cargan patalea, al bailar cada brazo sube y baja a contratiempo, al saludar alza
 * uno y al hablar gesticula.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param target - Pose a la que va.
 * @param acting - Lo que suman las emociones.
 * @param context - Lo que decidieron las fases anteriores.
 * @returns Qué tan rápido la están moviendo, en px/s.
 */
function moveArms(state: NovaState, input: NovaInput, target: Pose, acting: Acting, context: StepContext): number {
  const { dt, activity } = input
  const speed = Math.hypot(state.grabVx, state.grabVy)
  const flail = Math.sin(state.time * 15) * state.grabbed * (0.12 + Math.min(0.32, speed * 0.0005)) * context.motion
  const danceWave = context.isDancing ? Math.sin(context.beat) * 0.6 : 0
  state.waveTimer = Math.max(0, state.waveTimer - dt)
  const waveGoal = state.waveTimer > 0 && !context.held ? WAVE_ARM + Math.sin(state.time * 11) * 0.35 : null
  const gesture = activity === 'speaking' ? Math.sin(state.time * 5.5) * 0.28 * (0.3 + state.level) : 0
  const stiffness = 62
  const damping = 9
  // Un paso del resorte de un brazo: devuelve su nuevo ángulo y su nueva velocidad.
  const stepArm = (angle: number, velocity: number, goal: number): [number, number] => {
    const next = velocity + (stiffness * (goal - angle) - damping * velocity) * dt
    return [angle + next * dt, next]
  }
  // La alegría agita los brazos en proporción a lo que pesa dentro de la mezcla.
  const happiness = input.blend.find((item) => item.name === 'happy')?.intensity ?? 0
  const happyWave = Math.sin(state.time * 8) * 0.28 * happiness
  ;[state.armLeft, state.armLeftVelocity] = stepArm(state.armLeft, state.armLeftVelocity, target.armLeft + gesture + happyWave + acting.armLeft + flail + danceWave)
  ;[state.armRight, state.armRightVelocity] = stepArm(state.armRight, state.armRightVelocity, waveGoal ?? target.armRight - gesture - happyWave + acting.armRight - flail - danceWave)
  return speed
}
