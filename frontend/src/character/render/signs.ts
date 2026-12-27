/** Los signos que aparecen junto a Nova y las partículas que suelta. */

import { hex, pack, PixelBuffer } from '@/character/pixelBuffer'
import { type NovaState, type Particle } from '@/character/novaState'
import { ANGER_MARK, CLOUD, DIZZY_STAR, EXCLAMATION, MAGNIFIER, NOTE, OUTLINE, QUESTION, SCRIBBLE, SWEAT, TANGLE } from '@/character/render/palette'

/**
 * Dibuja una partícula según su tipo.
 *
 * @param buffer - Lienzo de destino.
 * @param particle - Partícula que se dibuja.
 */
/**
 * Dibuja un símbolo al doble de tamaño y con contorno oscuro, para que se lea sobre las llamas.
 *
 * @param buffer - Lienzo de destino.
 * @param rows - Filas del símbolo.
 * @param x - Columna de la esquina superior izquierda.
 * @param y - Fila de la esquina superior izquierda.
 * @param color - Color empaquetado del símbolo.
 */
function drawSign(buffer: PixelBuffer, rows: readonly string[], x: number, y: number, color: number) {
  // Duplica cada píxel a lo ancho y a lo alto, sin perder el aspecto de pixel art.
  const large = rows.flatMap((row) => {
    const wide = [...row].map((cell) => cell + cell).join('')
    return [wide, wide]
  })

  for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
    buffer.glyph(large, x + dx, y + dy, OUTLINE)
  }
  buffer.glyph(large, x, y, color)
}

/**
 * Mareada: unas estrellitas le dan vueltas alrededor de la cabeza, como en las caricaturas.
 *
 * @param buffer - Lienzo de destino.
 * @param time - Reloj de la animación, en segundos.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 */
function drawDizzyStars(buffer: PixelBuffer, time: number, hx: number, hy: number) {
  const color = pack(hex('#FFE98A'))
  for (let star = 0; star < 5; star++) {
    const angle = time * 4.5 + (star / 5) * Math.PI * 2
    const x = Math.round(hx + Math.cos(angle) * 30) - 2
    const y = Math.round(hy - 24 + Math.sin(angle) * 8) - 2
    // Con contorno oscuro, para que se lean encima de las llamas.
    for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) buffer.glyph(DIZZY_STAR, x + dx, y + dy, OUTLINE)
    buffer.glyph(DIZZY_STAR, x, y, color)
  }
}

/**
 * Dibuja las señales de cómic alrededor de la cabeza según lo que siente.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 */
export function drawSigns(buffer: PixelBuffer, state: NovaState, hx: number, hy: number) {
  const { feel, time } = state
  const threshold = 0.3

  if (state.dizzy > 0.25) drawDizzyStars(buffer, time, hx, hy)

  // Triste: una nube de lluvia sobre la cabeza.
  if (feel.sad > threshold) {
    drawSign(buffer, CLOUD, hx - 10, hy - 46 + Math.round(Math.sin(time) * 1), pack(hex('#7C8AB8')))
  }

  // Enojada: la marca de enfado late junto a la cabeza.
  if (feel.angry > threshold && Math.sin(time * 9) > -0.4) {
    drawSign(buffer, ANGER_MARK, hx + 18, hy - 30, pack(hex('#FF3B30')))
  }

  // Sorprendida: un signo de exclamación que salta.
  if (feel.surprised > threshold) {
    drawSign(buffer, EXCLAMATION, hx + 27, hy - 36 - Math.round(Math.abs(Math.sin(time * 7)) * 3), pack(hex('#FFE6B5')))
  }

  // Buscando: una lupa que flota; ocupa el lugar del signo de interrogación.
  if (state.keying > 0.5) {
    drawSign(buffer, MAGNIFIER, hx + 22 + Math.round(Math.sin(time * 3) * 2), hy - 40 + Math.round(Math.cos(time * 2) * 2), pack(hex('#7FE3FF')))
  }

  // Curiosa: un signo de interrogación que se balancea.
  if (feel.curious > threshold && state.keying <= 0.5) {
    drawSign(buffer, QUESTION, hx + 23 + Math.round(Math.sin(time * 2) * 2), hy - 38, pack(hex('#B8F0FF')))
  }

  // Preocupada o asustada: una gota grande de sudor resbala por el casco.
  if (feel.worried > threshold || feel.afraid > threshold) {
    const slide = ((time * 5) % 12) | 0
    drawSign(buffer, SWEAT, hx + 20, hy - 18 + slide, pack(hex('#A6DCFF')))
  }

  // Estresada: un garabato gira alrededor de la cabeza.
  if (feel.stressed > threshold) {
    const orbit = time * 4
    drawSign(buffer, SCRIBBLE, hx - 6 + Math.round(Math.cos(orbit) * 26), hy - 36 + Math.round(Math.sin(orbit) * 7), pack(hex('#FFE27A')))
    drawSign(buffer, SCRIBBLE, hx - 6 - Math.round(Math.cos(orbit) * 26), hy - 36 - Math.round(Math.sin(orbit) * 7), pack(hex('#FFB45E')))
  }

  // Frustrada: una maraña sobre la cabeza que cambia de lado.
  if (feel.frustrated > threshold) {
    drawSign(buffer, TANGLE, hx - 8 + Math.round(Math.sin(time * 6) * 2), hy - 46, pack(hex('#3A2C30')))
  }
}

/**
 * Dibuja una partícula según su tipo: estrella que crece y se apaga, chispa, gota, nota o garabato.
 *
 * @param buffer - Lienzo de destino.
 * @param particle - La partícula, con su vida restante.
 */
export function drawParticle(buffer: PixelBuffer, particle: Particle) {
  const progress = particle.life / particle.maxLife
  const color = pack(particle.color)
  const { x, y } = particle
  switch (particle.kind) {
    case 'star': {
      const size = Math.sin(progress * Math.PI) > 0.72 ? 2 : Math.sin(progress * Math.PI) > 0.3 ? 1 : 0
      buffer.set(x, y, color)
      for (let i = 1; i <= size; i++) {
        buffer.set(x + i, y, color)
        buffer.set(x - i, y, color)
        buffer.set(x, y + i, color)
        buffer.set(x, y - i, color)
      }
      break
    }
    case 'dot':
    case 'ember':
      buffer.set(x, y, color)
      break
    case 'drop':
      buffer.set(x, y, color)
      buffer.set(x, y + 1, color)
      break
    case 'question':
      buffer.glyph(QUESTION, x - 2, y - 3, color)
      break
    case 'note':
      buffer.glyph(NOTE, x - 2, y - 3, color)
      break
    case 'scribble':
      buffer.glyph(SCRIBBLE, x - 3, y - 2, color)
      break
    case 'steam':
      // Se expande y se desvanece mientras sube.
      buffer.glow(x, y, 3 + (1 - progress) * 4, particle.color, 0.35 + progress * 0.6, 2)
      break
  }
}
