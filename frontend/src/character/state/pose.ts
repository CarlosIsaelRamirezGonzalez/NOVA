/** La pose a la que va Nova según lo que siente y hace, y los gestos propios de cada emoción. */

import { blendPoses, type FlameRamp, type Pose } from '@/character/emotions'
import { hex, mix } from '@/character/pixelBuffer'
import { type NovaInput, type NovaState } from '@/character/state/types'
import { CANVAS_SIZE, HEAD_Y } from '@/character/state/constants'
import { emit } from '@/character/state/particles'
import { random } from '@/character/state/math'

/**
 * Calcula los gestos propios de cada emoción, en proporción a lo que pesa en la mezcla.
 *
 * @param state - Estado de la animación; se modifica directamente.
 * @param dt - Segundos transcurridos.
 * @param motion - Multiplicador de movimiento; se reduce si el usuario lo prefiere.
 * @returns Lo que hay que sumar a la mirada y a cada brazo.
 */
export function performEmotions(state: NovaState, dt: number, motion: number) {
  const { feel, time } = state

  // Feliz: baila de lado a lado y rebota estirándose.
  const danceX = Math.sin(time * 5) * 4 * feel.happy
  const bounce = Math.sin(time * 10) * 0.07 * feel.happy

  // Triste: suspira despacio; el pecho sube y baja cada varios segundos.
  const sigh = Math.sin(time * 1.2) ** 3 * 2 * feel.sad

  // Enojada: sacude los puños.
  const fistShake = Math.sin(time * 22) * 0.26 * feel.angry

  // Asustada: los ojos saltan nerviosos de un lado a otro.
  const dart = (Math.sin(time * 13) + Math.sin(time * 7.3)) * 0.7 * feel.afraid

  // Preocupada: va y viene, retuerce las manos y mira a los lados.
  const pacing = Math.sin(time * 0.9) * 7 * feel.worried
  const wringing = Math.sin(time * 6) * 0.2 * feel.worried
  const glance = Math.sin(time * 1.7) * 0.8 * feel.worried

  // Estresada: vibra, agita los brazos por turnos y le da un tic en los ojos.
  const jitter = Math.sin(time * 31) * 1.6 * feel.stressed
  const flail = Math.sin(time * 12) * 0.55 * feel.stressed
  state.eyeTwitch = Math.sin(time * 17) > 0.75 && feel.stressed > 0.25 ? 0.6 : 1

  // Frustrada: niega con la cabeza por tandas y resopla vapor cada cierto tiempo.
  const shakingBurst = Math.sin(time * 0.9) > 0.45 ? 1 : 0
  state.headShake = Math.sin(time * 9) * 2.6 * feel.frustrated * shakingBurst * motion
  state.huffTimer -= dt
  if (feel.frustrated > 0.2 && state.huffTimer <= 0) {
    state.huffTimer = 3.2
    const headX = CANVAS_SIZE / 2 + state.x
    const headY = HEAD_Y + state.y
    for (let i = 0; i < 10; i++) {
      const side = i % 2 === 0 ? -1 : 1
      emit(state, { kind: 'steam', x: headX + side * 26, y: headY - 2, vx: side * random(24, 44), vy: random(-16, -6), life: random(0.6, 1.1), color: hex('#E8E2EE') })
    }
  }

  // Combina los desplazamientos y la forma del cuerpo.
  state.actX = (danceX + pacing + jitter) * motion
  state.actY = sigh * motion
  state.bodyStretch = state.pose.bodyStretch + bounce * motion
  state.headSink = state.pose.headSink + sigh * 0.6

  return {
    gazeX: dart + glance,
    armLeft: fistShake + wringing + flail,
    armRight: -fistShake - wringing - flail,
  }
}

/**
 * Calcula la pose objetivo combinando la emoción con la actividad actual.
 *
 * @param input - Datos del paso actual.
 * @returns La pose a la que debe acercarse Nova.
 */
export function targetPose(input: NovaInput): Pose {
  const base = blendPoses(input.blend)
  return movingPose(input, base) ?? activityPose(input, base)
}

/**
 * La pose según cómo se mueve: cargada, bailando o volando por su cuenta.
 *
 * @param input - Datos del paso actual.
 * @param base - La pose de lo que siente.
 * @returns La pose, o `null` si no se está moviendo así.
 */
function movingPose(input: NovaInput, base: Pose): Pose | null {
  // La cargan: alza los brazos como si colgara, y las llamas se agitan.
  if (input.grab.held) {
    return {
      ...base,
      armLeft: 2.5,
      armRight: 2.5,
      hairWild: Math.max(base.hairWild, 1.3),
      hairSpeed: base.hairSpeed * 1.5,
      bobHeight: 0,
      lift: base.lift - 5,
    }
  }
  // Baila: alza los brazos, y las llamas se avivan con el ritmo.
  if (input.isDancing) {
    return {
      ...base,
      armLeft: 1.85,
      armRight: 1.85,
      hairWild: Math.max(base.hairWild, 1.4),
      hairSpeed: base.hairSpeed * 1.5,
      eyeSmile: Math.max(base.eyeSmile, 0.55),
      sparkleRate: Math.max(base.sparkleRate, 14),
    }
  }
  // Va volando: lleva los brazos hacia el frente, y si no siente nada en particular, va contenta.
  if (Math.hypot(input.grab.vx, input.grab.vy) > 20) {
    return {
      ...base,
      armLeft: 1.25,
      armRight: 1.25,
      hairWild: Math.max(base.hairWild, 1.1),
      bobHeight: base.bobHeight * 0.5,
      eyeSmile: input.blend.length === 0 ? Math.max(base.eyeSmile, 0.3) : base.eyeSmile,
    }
  }
  return null
}

/**
 * La pose según lo que está haciendo: pensar, teclear o escuchar.
 *
 * @param input - Datos del paso actual.
 * @param base - La pose de lo que siente.
 * @returns La pose; la de lo que siente si no está haciendo nada en particular.
 */
function activityPose(input: NovaInput, base: Pose): Pose {
  if (input.activity === 'thinking') {
    return {
      ...base,
      armRight: 1.7,
      hairSpeed: base.hairSpeed * 0.75,
      bobHeight: base.bobHeight * 0.7,
      sparkleRate: Math.max(base.sparkleRate, 5),
    }
  }
  if (['searching', 'reading', 'writing', 'browsing'].includes(input.activity)) {
    // Las manos bajan hacia el teclado, a los lados del cuerpo para que se vean teclear.
    return { ...base, armLeft: 0.42, armRight: 0.42, bobHeight: base.bobHeight * 0.4 }
  }
  if (input.activity === 'listening') {
    return { ...base, armLeft: base.armLeft + 0.3, armRight: base.armRight + 0.3, lift: base.lift - 1 }
  }
  return base
}

/**
 * Interpola las escalas de color de las llamas.
 *
 * @param current - Escala actual.
 * @param target - Escala objetivo.
 * @param t - Avance de la mezcla, de 0 a 1.
 * @returns La escala intermedia.
 */
export function blendRamp(current: FlameRamp, target: FlameRamp, t: number): FlameRamp {
  return {
    back: mix(current.back, target.back, t),
    deep: mix(current.deep, target.deep, t),
    mid: mix(current.mid, target.mid, t),
    light: mix(current.light, target.light, t),
    core: mix(current.core, target.core, t),
  }
}
