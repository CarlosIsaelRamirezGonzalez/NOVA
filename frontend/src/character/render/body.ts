/** El cuerpo de Nova: el portal de donde aparece, el torso, los brazos y la compu. */

import { hex, mix, pack, PixelBuffer, type RGB } from '@/character/pixelBuffer'
import { CANVAS_SIZE, type NovaState } from '@/character/novaState'
import { CHEST, LAPTOP_LID, LAPTOP_LID_LIGHT, LAVENDER, LAVENDER_DARK, LETTER_N, OUTLINE, PORTAL_BRIGHT, PORTAL_DARK, PORTAL_MID, SCREEN_LIGHT, TAIL, TAIL_DARK, WHITE, WHITE_SOFT } from '@/character/render/palette'
import { ARM_REACH, BODY_RADIUS, MIN_VISIBLE, SHOULDER_ANGLE, onRound, profileAmount } from '@/character/render/geometry'

/**
 * Dibuja el portal del suelo y los rayos que suben de él.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 */
export function drawPortal(buffer: PixelBuffer, state: NovaState) {
  const cx = CANVAS_SIZE / 2 + Math.round(state.x * 0.25)
  const cy = 147
  // El portal se apaga mientras la cargan: ya no está parada sobre él.
  const energy = (0.6 + state.level * 0.4 + Math.max(0, -state.pose.lift) * 0.04) * (1 - state.grabbed * 0.92)
  const ramp = state.pose.ramp

  // Anillos concéntricos: del más ancho y oscuro al más pequeño y brillante.
  const rings: Array<[number, number, RGB]> = [
    [56, 10, mix(PORTAL_DARK, ramp.back, 0.8)],
    [44, 8, mix(PORTAL_DARK, ramp.deep, 0.8)],
    [32, 6, mix(PORTAL_MID, ramp.deep, 0.8)],
    [20, 4, mix(PORTAL_BRIGHT, ramp.mid, 0.8)],
  ]
  rings.forEach(([rx, ry, color], index) => {
    const pulse = Math.sin(state.time * 2.2 - index * 0.9) * 0.1
    const alpha = (0.26 + index * 0.13 + pulse) * energy
    for (let dy = -Math.ceil(ry); dy <= ry; dy++) {
      for (let dx = -Math.ceil(rx); dx <= rx; dx++) {
        const inside = (dx / rx) ** 2 + (dy / ry) ** 2
        if (inside <= 1 && inside > 0.76) buffer.blend(cx + dx, cy + dy, color, Math.min(1, alpha * 2.2))
        else if (inside <= 0.76) buffer.blend(cx + dx, cy + dy, color, alpha * 0.4)
      }
    }
  })

  // Destello del centro: horizontal, como luz sobre el suelo.
  if (state.grabbed > 0.6) return
  const coreLight = pack(mix(ramp.light, hex('#FFFFFF'), 0.5))
  const reach = 7 + Math.round(state.level * 4)
  for (let dx = -reach; dx <= reach; dx++) {
    const thickness = Math.abs(dx) < reach * 0.4 ? 1 : 0
    for (let dy = -thickness; dy <= thickness; dy++) buffer.set(cx + dx, cy + dy, coreLight)
  }
  for (let dy = -3; dy <= 3; dy++) buffer.set(cx, cy + dy, coreLight)

  // Rayos que suben del portal.
  for (let i = 0; i < 15; i++) {
    const x = cx - 42 + i * 6 + Math.round(Math.sin(i * 7.3) * 2)
    const speed = 0.55 + ((i * 37) % 10) / 16
    const cycle = (state.time * speed + i * 0.37) % 1
    const baseY = cy - 2 - cycle * 34
    const height = 3 + (i * 13) % 9
    const color = i % 3 === 0 ? ramp.light : ramp.mid
    for (let j = 0; j < height; j++) {
      buffer.blend(x, baseY - j, color, (1 - cycle) * (1 - j / height) * 0.8 * energy)
    }
  }
}

/**
 * Dibuja el cuerpo fila por fila: torso, vientre más oscuro y una cola en punta.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param cx - Columna del centro del cuerpo.
 * @param top - Fila donde empieza el cuerpo.
 */
export function drawBody(buffer: PixelBuffer, state: NovaState, cx: number, top: number) {
  const height = Math.round(48 * state.bodyStretch)
  const yaw = state.bodyYaw
  const turned = profileAmount(yaw)
  const direction = Math.sign(Math.sin(yaw))
  for (let row = 0; row <= height; row++) {
    // Ancho de la fila: cuello, hombros, vientre y luego la cola, que se afina hasta la punta.
    const t = row / height
    const taper = (t - 0.52) / 0.48
    const frontWidth =
      t < 0.1
        ? 10 + (t / 0.1) * 3.4
        : t < 0.52
          ? 13.4 + ((t - 0.1) / 0.42) * 1.4
          : 14.8 * (1 - taper) ** 0.78 * (1 - taper * taper * 0.18)
    // De perfil es más angosto: el pecho sale hacia el frente y la cola se curva hacia atrás.
    const width = frontWidth * (1 - turned * 0.16)
    const chest = direction * turned * 2 * Math.max(0, 1 - t * 2)
    const tailCurve = -direction * turned * 8 * t * t
    // La cola se balancea más cuanto más cerca está de la punta.
    const center = cx + state.tailSway * t * t * 1.8 + chest + tailCurve
    const left = Math.round(center - width)
    const right = Math.round(center + width)
    for (let x = left; x <= right; x++) {
      const across = (x - center) / Math.max(width, 1)
      // El borde entre tonos va dentado, como la tela de la hoja del personaje. De perfil, el lado
      // de la espalda queda en sombra.
      const jag = Math.sin(across * 13) * 0.016
      const depth = t + jag + across * across * 0.08 - across * direction * turned * 0.18
      let color = WHITE
      if (depth > 0.96) color = TAIL_DARK
      else if (depth > 0.88) color = TAIL
      else if (depth > 0.78) color = LAVENDER_DARK
      else if (depth > 0.65) color = LAVENDER
      else if (depth > 0.52) color = WHITE_SOFT
      // La orilla de la derecha lleva una sombra de un píxel, que le da volumen.
      if (x === right && depth < 0.67) color = WHITE_SOFT
      buffer.set(x, top + row, color)
    }
  }

  drawChestMarks(buffer, cx, top, yaw)
}

/**
 * Dibuja las marcas del cuello y la letra del pecho, que giran con el cuerpo.
 *
 * @param buffer - Lienzo de destino.
 * @param cx - Columna del centro del cuerpo.
 * @param top - Fila donde empieza el cuerpo.
 * @param yaw - Giro del cuerpo, en radianes.
 */
function drawChestMarks(buffer: PixelBuffer, cx: number, top: number, yaw: number) {
  // Marcas del cuello, donde la tela se junta con los hombros.
  for (const side of [-1, 1]) {
    const collar = onRound(BODY_RADIUS, side * 0.95 + yaw)
    if (collar.facing < MIN_VISIBLE) continue
    for (let row = 0; row < 3; row++) buffer.set(cx + collar.x + side * row * 0.6, top + 1 + row, LAVENDER_DARK)
  }

  // La letra va pintada sobre el pecho: al girar se recorre y se angosta con él.
  LETTER_N.forEach((rowText, row) => {
    for (let column = 0; column < rowText.length; column++) {
      if (rowText[column] === ' ') continue
      const point = onRound(BODY_RADIUS, yaw + (column - 3) / BODY_RADIUS)
      if (point.facing > MIN_VISIBLE) buffer.set(cx + point.x, top + 7 + row, CHEST)
    }
  })
}

/**
 * Dibuja un brazo con su sombra debajo.
 *
 * @param buffer - Lienzo de destino.
 * @param cx - Columna del centro del cuerpo.
 * @param cy - Fila donde empieza el cuerpo.
 * @param side - Lado del cuerpo: -1 izquierdo, 1 derecho.
 * @param angle - Ángulo del brazo: 0 abajo, PI arriba.
 * @param lift - Cuánto se acorta el brazo, en píxeles; al teclear, la mano sube y baja.
 * @param yaw - Giro del cuerpo: de perfil, el brazo apunta según qué tan alzado esté.
 * @param isFar - Si va del otro lado del cuerpo, donde queda un poco en sombra.
 */
export function drawArm(
  buffer: PixelBuffer,
  cx: number,
  cy: number,
  side: -1 | 1,
  angle: number,
  lift: number,
  yaw: number,
  isFar: boolean,
) {
  const reach = ARM_REACH - lift
  const steps = 18
  const turned = profileAmount(yaw)
  const shoulder = onRound(BODY_RADIUS, side * SHOULDER_ANGLE + yaw).x
  // De espaldas, cada brazo sale del lado donde quedó su hombro; de perfil, apunta hacia el frente.
  // Si cuelga va un poco hacia atrás; si lo alza, hacia el frente.
  const forward = Math.max(-0.8, Math.min(1, (angle - 1) / 0.4))
  const pointing = Math.sign(shoulder) * (1 - turned) + Math.sign(Math.sin(yaw)) * turned * forward
  const shoulderX = cx + shoulder
  const shoulderY = cy + 4
  // Punto del brazo a lo largo de su largo: 0 en el hombro y 1 en la mano.
  const point = (s: number) => ({
    x: shoulderX + pointing * Math.sin(angle) * reach * s,
    y: shoulderY + Math.cos(angle) * reach * s,
  })
  // De perfil va encima del cuerpo, que es del mismo color: un borde lo separa.
  if (turned > 0.3 && !isFar) {
    for (let i = 0; i <= steps; i++) {
      const s = i / steps
      const { x, y } = point(s)
      buffer.disc(x, y, 4.6 + s * 2.2, LAVENDER_DARK)
    }
  }

  // Primero la sombra, desplazada un píxel hacia abajo; luego el brazo encima.
  for (let i = 0; i <= steps; i++) {
    const s = i / steps
    const { x, y } = point(s)
    buffer.disc(x + 0.5, y + 1, 3.6 + s * 2.2, isFar ? LAVENDER_DARK : LAVENDER)
  }
  for (let i = 0; i <= steps; i++) {
    const s = i / steps
    const { x, y } = point(s)
    const color = isFar ? LAVENDER : i > steps * 0.86 ? WHITE_SOFT : WHITE
    buffer.disc(x - 0.5, y, 3.2 + s * 2, color)
  }
}

/**
 * Dibuja la compu que aparece cuando Nova busca en internet. Mira hacia ella, así que se ve
 * la parte de atrás de la tapa, y sus manos entran y salen por detrás al teclear.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param cx - Columna del centro del cuerpo.
 * @param top - Fila donde empieza el cuerpo.
 */
export function drawLaptop(buffer: PixelBuffer, state: NovaState, cx: number, top: number) {
  const shown = state.typing
  if (shown < 0.02) return

  // Sube desde el portal mientras se materializa.
  const lidTop = top + 16 + Math.round((1 - shown) * 16)
  const halfWidth = 25
  const lidHeight = 22
  const previousReveal = buffer.reveal
  buffer.reveal = shown

  // La luz de la pantalla se asoma por encima de la tapa.
  const flicker = 0.16 + Math.sin(state.time * 9) * 0.03
  buffer.glow(cx, lidTop - 1, 24, SCREEN_LIGHT, flicker * shown, 3)

  // Tapa: contorno, relleno y un borde superior más claro que le da volumen.
  for (let y = lidTop; y <= lidTop + lidHeight; y++) {
    const isCorner = y === lidTop
    const left = cx - halfWidth + (isCorner ? 1 : 0)
    const right = cx + halfWidth - (isCorner ? 1 : 0)
    for (let x = left; x <= right; x++) {
      const isEdge = x === left || x === right || y === lidTop || y === lidTop + lidHeight
      const isHighlight = y <= lidTop + 2
      buffer.set(x, y, isEdge ? OUTLINE : isHighlight ? LAPTOP_LID_LIGHT : LAPTOP_LID)
    }
  }

  // Logotipo de la tapa: la misma N de su pecho, encendida.
  const pulse = 0.5 + Math.sin(state.time * 3) * 0.3
  buffer.glyph(LETTER_N, cx - 3, lidTop + 8, pack(mix(SCREEN_LIGHT, hex('#FFFFFF'), pulse)))

  // Base del teclado, un poco más ancha, de la que solo se ve el canto frontal.
  const baseTop = lidTop + lidHeight + 1
  for (let y = baseTop; y <= baseTop + 3; y++) {
    const isEdge = y === baseTop + 3
    for (let x = cx - halfWidth - 3; x <= cx + halfWidth + 3; x++) {
      const isSide = x === cx - halfWidth - 3 || x === cx + halfWidth + 3
      buffer.set(x, y, isEdge || isSide ? OUTLINE : y === baseTop ? WHITE_SOFT : LAVENDER)
    }
  }

  buffer.reveal = previousReveal
}
