/** Las partículas de ambiente: estrellas, gotas, chispas y notas según lo que siente. */

import { type Emotion } from '@/character/emotions'
import { hex, type RGB } from '@/character/pixelBuffer'
import { type NovaState, type Particle } from '@/character/state/types'
import { MAX_PARTICLES } from '@/character/state/constants'
import { random } from '@/character/state/math'

/** Colores de los destellos según la emoción. */
const STAR_COLORS = {
  neutral: [hex('#A9D6FF'), hex('#C58BF2'), hex('#6F86FF')],
  happy: [hex('#FFE98A'), hex('#6FD3FF'), hex('#FFFFFF')],
  sad: [hex('#86A9D8')],
  angry: [hex('#FFA53A'), hex('#FF5B2E')],
  surprised: [hex('#FFFFFF'), hex('#FFE6B5'), hex('#A9D6FF')],
  curious: [hex('#B8F0FF'), hex('#A9D6FF')],
  afraid: [hex('#CFCFEE'), hex('#918FC9')],
  worried: [hex('#A0CFD6'), hex('#5A92B8')],
  stressed: [hex('#F2CE5E'), hex('#D98A5E')],
  frustrated: [hex('#D99A5A'), hex('#B9683A')],
} satisfies Record<Emotion, RGB[]>

/**
 * Agrega una partícula, retirando la más antigua si se llegó al límite.
 *
 * @param state - Estado de la animación.
 * @param particle - Partícula nueva.
 */
export function emit(state: NovaState, particle: Omit<Particle, 'maxLife'>) {
  if (state.particles.length >= MAX_PARTICLES) state.particles.shift()
  state.particles.push({ ...particle, maxLife: particle.life })
}

/**
 * Suelta una partícula propia de la emoción actual alrededor del personaje.
 *
 * @param state - Estado de la animación.
 * @param emotion - Emoción que origina la partícula.
 * @param headX - Columna de la cabeza.
 * @param headY - Fila de la cabeza.
 * @param level - Volumen actual de la voz, de 0 a 1.
 */
export function spawnAmbient(state: NovaState, emotion: Emotion, headX: number, headY: number, level: number) {
  // Calcula una posición por defecto en el arco superior, alrededor de las llamas.
  const pick = STAR_COLORS[emotion]
  const color = pick[Math.floor(Math.random() * pick.length)]
  const angle = random(-Math.PI * 1.05, 0.05)
  const distance = random(26, 52)
  const x = headX + Math.cos(angle) * distance
  const y = headY + Math.sin(angle) * distance * 0.95

  // Algunas emociones sustituyen el destello por su propia partícula.
  if (emitFeeling(state, emotion, headX, headY, color)) return

  // Destello normal para las demás emociones, o si el azar no eligió una especial.
  emit(state, {
    kind: Math.random() < 0.6 ? 'star' : 'dot',
    x,
    y,
    vx: random(-1.5, 1.5),
    vy: random(-5, -1) - level * 8,
    life: random(0.7, 1.8),
    color,
  })
}

/**
 * Suelta la partícula propia de una emoción, si el azar la elige: lágrimas, brasas, sudor, vapor.
 *
 * @param state - Estado de la animación.
 * @param emotion - Emoción que origina la partícula.
 * @param headX - Columna de la cabeza.
 * @param headY - Fila de la cabeza.
 * @param color - Color que ya se eligió para el destello, que usan las brasas.
 * @returns Si soltó una; si no, va el destello normal.
 */
function emitFeeling(state: NovaState, emotion: Emotion, headX: number, headY: number, color: RGB): boolean {
  switch (emotion) {
    case 'sad':
      if (Math.random() < 0.55) {
        const side = Math.random() < 0.5 ? -1 : 1
        emit(state, { kind: 'drop', x: headX + side * 9, y: headY + 7, vx: 0, vy: 15, life: 1.1, color: hex('#8FC3F2') })
        return true
      }
      break
    case 'angry':
      emit(state, { kind: 'ember', x: headX + random(-30, 30), y: headY - random(-4, 26), vx: random(-7, 7), vy: random(-30, -15), life: random(0.5, 1.1), color })
      return true
    case 'curious':
      if (Math.random() < 0.12) {
        emit(state, { kind: 'question', x: headX + 26, y: headY - 28, vx: 1, vy: -4, life: 1.6, color: hex('#B8F0FF') })
        return true
      }
      break
    case 'afraid':
    case 'worried':
      // Gotas de sudor frío que resbalan por los lados del casco.
      if (Math.random() < (emotion === 'afraid' ? 0.45 : 0.6)) {
        const side = Math.random() < 0.5 ? -1 : 1
        emit(state, { kind: 'drop', x: headX + side * random(20, 25), y: headY - random(2, 12), vx: side * 2, vy: 19, life: 0.8, color: hex('#BFE6FF') })
        return true
      }
      break
    case 'stressed':
      // Garabatos de saturación que aparecen sobre la cabeza.
      if (Math.random() < 0.22) {
        emit(state, { kind: 'scribble', x: headX + random(-26, 26), y: headY - random(36, 50), vx: random(-3, 3), vy: -3, life: 0.9, color: hex('#FFE27A') })
        return true
      }
      break
    case 'frustrated':
      // Vapor que sale a ambos lados de la cabeza, como un resoplido.
      if (Math.random() < 0.8) {
        const side = Math.random() < 0.5 ? -1 : 1
        emit(state, { kind: 'steam', x: headX + side * 26, y: headY - 3, vx: side * random(14, 24), vy: random(-13, -7), life: random(0.7, 1.2), color: hex('#D8D2E0') })
        return true
      }
      break
    default:
      break
  }
  return false
}
