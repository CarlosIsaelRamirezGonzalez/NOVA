/** Dibujo de Nova: convierte el estado de la simulación en píxeles. */

import { PixelBuffer } from '@/character/pixelBuffer'
import { CANVAS_SIZE, HEAD_Y, type NovaState } from '@/character/novaState'
import { drawArm, drawBody, drawLaptop, drawPortal } from '@/character/render/body'
import { drawFlames, drawNapeFlames } from '@/character/render/flames'
import { BODY_RADIUS, SHOULDER_ANGLE, onRound, profileAmount } from '@/character/render/geometry'
import { drawHead } from '@/character/render/head'
import { drawParticle, drawSigns } from '@/character/render/signs'

/**
 * Dibuja un cuadro completo, de atrás hacia adelante.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 */
export function renderNova(buffer: PixelBuffer, state: NovaState) {
  // El portal siempre es visible, incluso antes de que aparezca Nova.
  buffer.clear()
  buffer.reveal = 1
  drawPortal(buffer, state)

  // Posición del cuadro; la cabeza se adelanta un poco hacia donde mira.
  const cx = Math.round(CANVAS_SIZE / 2 + state.x + state.shakeX + state.actX)
  const bodyTop = Math.round(HEAD_Y + state.y) + 18
  const hy = Math.round(HEAD_Y + state.y + state.headSink)
  // La cabeza se adelanta hacia donde mira y a donde va.
  const hx = cx + Math.round(state.lookX * 1.2 + state.headShake + Math.sin(state.headYaw) * 3)

  // Las capas de Nova comparten el efecto de materializarse al aparecer.
  buffer.reveal = state.appear >= 1 ? 1 : state.appear ** 1.4
  buffer.glow(hx, hy - 10, 68, state.pose.ramp.mid, 0.13 + state.level * 0.2, 9)
  drawFlames(buffer, state, hx, hy)
  // El brazo que al girar quedó del otro lado se dibuja antes que el cuerpo, para que lo tape.
  const arms = [
    { side: -1 as const, angle: state.armLeft, lift: state.reachLeft },
    { side: 1 as const, angle: state.armRight, lift: state.reachRight },
  ].map((arm) => ({ ...arm, isFar: onRound(BODY_RADIUS, arm.side * SHOULDER_ANGLE + state.bodyYaw).facing < -0.5 }))
  // Dibuja los brazos de un lado del cuerpo: los de atrás antes que el torso, los de enfrente después.
  const drawArms = (isFar: boolean) => {
    for (const arm of arms) {
      // De perfil, el cuerpo tapa por completo el brazo del otro lado.
      const isHidden = arm.isFar && profileAmount(state.bodyYaw) > 0.8
      if (arm.isFar === isFar && !isHidden) drawArm(buffer, cx, bodyTop, arm.side, arm.angle, arm.lift, state.bodyYaw, isFar)
    }
  }
  drawArms(true)
  drawBody(buffer, state, cx, bodyTop)
  drawArms(false)
  drawLaptop(buffer, state, cx, bodyTop)
  drawHead(buffer, state, hx, hy)
  drawNapeFlames(buffer, state, hx, hy)
  drawSigns(buffer, state, hx, hy)
  buffer.reveal = 1

  // Las partículas van encima de todo.
  for (const particle of state.particles) drawParticle(buffer, particle)
}
