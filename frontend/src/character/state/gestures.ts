/** Los gestos de Nova: calmarse, marearse al sacudirla, saludar, bailar, girar, voltearse, sobresaltarse y brincar. */

import { hex } from '@/character/pixelBuffer'
import { type NovaInput, type NovaState } from '@/character/state/types'
import { emit } from '@/character/state/particles'
import { CANVAS_SIZE, DIZZY_SECONDS, HEAD_Y, SHAKE_DECAY_PER_SECOND, SHAKE_MIN_SPEED, SHAKE_REVERSALS_TO_DIZZY, SHOW_BACK_SECONDS, WAVE_SECONDS } from '@/character/state/constants'

/**
 * Efecto al calmarla: un anillo de destellos suaves que se abre despacio.
 *
 * @param state - Estado de la animación.
 */
export function soothe(state: NovaState) {
  const particleCount = 20
  for (let i = 0; i < particleCount; i++) {
    const angle = (i / particleCount) * Math.PI * 2
    emit(state, {
      kind: 'star',
      x: CANVAS_SIZE / 2 + state.x,
      y: HEAD_Y + state.y,
      vx: Math.cos(angle) * 20,
      vy: Math.sin(angle) * 17,
      life: 1.4,
      color: hex('#BFE6FF'),
    })
  }
}

/**
 * Cuenta las sacudidas mientras la cargan; con suficientes cambios de dirección, se marea.
 *
 * @param state - Estado de la animación.
 * @param grab - Si la están cargando y a qué velocidad.
 * @param dt - Segundos transcurridos.
 */
export function trackShaking(state: NovaState, grab: NovaInput['grab'], dt: number) {
  state.shakeAmount = Math.max(0, state.shakeAmount - SHAKE_DECAY_PER_SECOND * dt)
  state.dizzy = Math.max(0, state.dizzy - dt)
  if (!grab.held) {
    state.shakeSignX = 0
    state.shakeSignY = 0
    return
  }
  if (Math.abs(grab.vx) > SHAKE_MIN_SPEED) {
    const sign = Math.sign(grab.vx)
    if (state.shakeSignX !== 0 && sign !== state.shakeSignX) state.shakeAmount += 1
    state.shakeSignX = sign
  }
  if (Math.abs(grab.vy) > SHAKE_MIN_SPEED) {
    const sign = Math.sign(grab.vy)
    if (state.shakeSignY !== 0 && sign !== state.shakeSignY) state.shakeAmount += 1
    state.shakeSignY = sign
  }
  if (state.shakeAmount >= SHAKE_REVERSALS_TO_DIZZY) {
    state.dizzy = DIZZY_SECONDS
    state.shakeAmount = SHAKE_REVERSALS_TO_DIZZY - 1
  }
}

/**
 * Hace que salude con la mano.
 *
 * @param state - Estado de la animación.
 */
export function startWave(state: NovaState) {
  state.waveTimer = WAVE_SECONDS
}

/**
 * Hace que baile, por ejemplo si se lo pides.
 *
 * @param state - Estado de la animación.
 */
export function startDance(state: NovaState) {
  if (state.dance < 0) state.dance = 0
}

/**
 * Empieza una vuelta completa; si ya está dando una, no la reinicia.
 *
 * @param state - Estado de la animación.
 */
export function startSpin(state: NovaState) {
  if (state.isSpinning) return
  state.isSpinning = true
  state.spin = 0
}

/**
 * Hace que enseñe la espalda unos segundos.
 *
 * @param state - Estado de la animación.
 */
export function showBack(state: NovaState) {
  state.backTimer = SHOW_BACK_SECONDS
}

/**
 * Reacción al interrumpirla: un sobresalto breve, sin destellos.
 *
 * @param state - Estado de la animación.
 */
export function flinch(state: NovaState) {
  state.jolt = 0.7
}

/**
 * Reacción al hacerle clic: un brinco y un anillo de destellos.
 *
 * @param state - Estado de la animación.
 */
export function poke(state: NovaState) {
  state.jolt = 1
  for (let i = 0; i < 14; i++) {
    const angle = (i / 14) * Math.PI * 2
    emit(state, {
      kind: 'star',
      x: CANVAS_SIZE / 2 + state.x,
      y: HEAD_Y + state.y,
      vx: Math.cos(angle) * 34,
      vy: Math.sin(angle) * 30,
      life: 0.55,
      color: hex('#FFE6B5'),
    })
  }
}
