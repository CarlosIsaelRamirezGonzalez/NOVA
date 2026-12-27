/** El estado inicial de Nova: tranquila, de frente y a punto de aparecer. */

import { EMOTIONS, type Emotion } from '@/character/emotions'
import { POSES } from '@/character/poses'
import { type NovaState } from '@/character/state/types'

/**
 * Crea el estado inicial, con Nova tranquila y aún sin materializarse.
 *
 * @returns El estado listo para simular.
 */
export function createNovaState(): NovaState {
  const pose = { ...POSES.neutral }
  return {
    time: 0,
    phase: 0,
    hairPhase: 0,
    appear: 0,
    pose,
    emotion: 'neutral',
    feel: Object.fromEntries(EMOTIONS.map((name) => [name, name === 'neutral' ? 1 : 0])) as Record<Emotion, number>,
    level: 0,
    jolt: 0,
    particles: [],
    sparkleBudget: 0,
    ...bodyAtRest(pose.armLeft, pose.armRight),
    ...gazeAtRest(),
    ...turnsAtRest(),
    ...gesturesAtRest(),
  }
}

/**
 * El cuerpo quieto: en su lugar, con los brazos de su pose y sin moverse.
 *
 * @param armLeft - Ángulo inicial del brazo izquierdo.
 * @param armRight - Ángulo inicial del brazo derecho.
 * @returns La parte del estado que describe el cuerpo.
 */
function bodyAtRest(armLeft: number, armRight: number) {
  return {
    armLeft,
    armRight,
    armLeftVelocity: 0,
    armRightVelocity: 0,
    x: 0,
    xVelocity: 0,
    y: 0,
    shakeX: 0,
    tailSway: 0,
    actX: 0,
    actY: 0,
    headShake: 0,
    bodyStretch: 1,
    headSink: 0,
    eyeTwitch: 1,
    huffTimer: 0,
  }
}

/**
 * La mirada al frente, con el primer parpadeo a los dos segundos.
 *
 * @returns La parte del estado que describe la mirada.
 */
function gazeAtRest() {
  return {
    lookX: 0,
    lookY: 0,
    blink: 0,
    nextBlink: 2,
    wanderX: 0,
    wanderY: 0,
    sinceMoved: 0,
    lastPointer: null,
  }
}

/**
 * De frente, sin girar, sin que la carguen y sin dar vueltas.
 *
 * @returns La parte del estado que describe los giros y la carga.
 */
function turnsAtRest() {
  return {
    grabbed: 0,
    grabVx: 0,
    grabVy: 0,
    wasHeld: false,
    headYaw: 0,
    bodyYaw: 0,
    flameYaw: 0,
    faceYaw: 0,
    faceYawVelocity: 0,
    torsoYaw: 0,
    spin: 0,
    isSpinning: false,
    backTimer: 0,
  }
}

/**
 * Sin gestos en curso: ni mareada, ni saludando, ni bailando, ni tecleando.
 *
 * @returns La parte del estado que describe los gestos.
 */
function gesturesAtRest() {
  return {
    dizzy: 0,
    shakeAmount: 0,
    shakeSignX: 0,
    shakeSignY: 0,
    waveTimer: 0,
    dance: -1,
    lastExcitement: 0,
    typing: 0,
    keying: 0,
    reachLeft: 0,
    reachRight: 0,
  }
}
