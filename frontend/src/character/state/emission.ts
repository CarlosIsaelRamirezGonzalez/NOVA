/** La fase del paso que suelta partículas: de ambiente, al pensar, al teclear, al arrastrarla y la lluvia. */

import { sampleEmotion } from '@/character/emotions'
import { hex } from '@/character/pixelBuffer'
import { type NovaInput, type NovaState } from '@/character/state/types'
import { CANVAS_SIZE, HEAD_Y } from '@/character/state/constants'
import { random } from '@/character/state/math'
import { emit, spawnAmbient } from '@/character/state/particles'
import { type StepContext } from '@/character/state/stepContext'

/**
 * Genera las partículas: de ambiente según lo que siente, al aparecer, al pensar, al teclear, al
 * arrastrarla y la lluvia de la tristeza.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param context - Lo que decidieron las fases anteriores.
 */
export function emitParticles(state: NovaState, input: NovaInput, context: StepContext) {
  const { dt, activity } = input
  const headX = CANVAS_SIZE / 2 + state.x
  const headY = HEAD_Y + state.y
  const rate = (state.pose.sparkleRate + state.level * 10) * context.motion
  if (state.appear >= 1) {
    state.sparkleBudget += rate * dt
    while (state.sparkleBudget >= 1) {
      state.sparkleBudget -= 1
      // Cada partícula sale de una emoción al azar según su peso: las mezclas se ven mezcladas.
      spawnAmbient(state, sampleEmotion(input.blend), headX, headY, state.level)
    }
  } else if (Math.random() < dt * 28) {
    // Mientras se materializa, las chispas llegan hacia ella desde un círculo.
    const angle = random(0, Math.PI * 2)
    const distance = random(24, 48)
    emit(state, { kind: 'star', x: headX + Math.cos(angle) * distance, y: headY + 20 + Math.sin(angle) * distance, vx: -Math.cos(angle) * 28, vy: -Math.sin(angle) * 28, life: 0.7, color: hex('#A9D6FF') })
  }
  // Mientras piensa, unos puntos orbitan alrededor de las llamas.
  if (activity === 'thinking' && Math.random() < dt * 7) {
    emit(state, { kind: 'dot', x: headX + Math.cos(state.time * 3.4) * 32, y: headY - 26 + Math.sin(state.time * 3.4) * 11, vx: 0, vy: 0, life: 0.6, color: hex('#FFE6B5') })
  }
  // Cada tecla suelta una chispa junto a las manos.
  if (context.searching && state.typing > 0.8 && !input.reducedMotion && Math.random() < dt * 11) {
    const side = Math.random() < 0.5 ? -1 : 1
    emit(state, { kind: 'dot', x: headX + state.actX + side * random(3, 13), y: headY + 33, vx: side * random(2, 10), vy: random(-30, -14), life: 0.45, color: hex('#7FE3FF') })
  }
  emitTrail(state, input, context.speed, headX, headY)
  // La nube de la tristeza deja caer lluvia.
  if (state.feel.sad > 0.3 && Math.random() < dt * 9 * state.feel.sad) {
    emit(state, { kind: 'drop', x: headX + random(-13, 13), y: headY - 34, vx: 0, vy: 34, life: 0.42, color: hex('#8FC3F2') })
  }
}

/**
 * Deja una estela de chispas detrás de ella al moverla rápido.
 *
 * @param state - Estado de la animación.
 * @param input - Datos del paso actual.
 * @param speed - Qué tan rápido la mueven, en px/s.
 * @param headX - Columna de la cabeza.
 * @param headY - Fila de la cabeza.
 */
function emitTrail(state: NovaState, input: NovaInput, speed: number, headX: number, headY: number) {
  if (state.grabbed > 0.5 && speed > 120 && !input.reducedMotion && Math.random() < input.dt * 30) {
    const direction = Math.max(speed, 1)
    emit(state, {
      kind: 'star',
      // Salen de detrás de ella: encima de la cara parecerían manchas en el visor.
      x: headX - (state.grabVx / direction) * 24 + random(-8, 8),
      y: headY - (state.grabVy / direction) * 24 + random(-10, 22),
      vx: (-state.grabVx / direction) * random(24, 60),
      vy: (-state.grabVy / direction) * random(24, 60),
      life: random(0.3, 0.6),
      color: hex('#BFE6FF'),
    })
  }
}
