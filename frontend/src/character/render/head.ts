/** La cabeza de Nova: el casco, el visor, los ojos y lo que siente dentro del visor. */

import { hex, mix, pack, PixelBuffer } from '@/character/pixelBuffer'
import { type NovaState } from '@/character/novaState'
import { EYE_ANGLE, FACE_TURN, GEM_TURN, HEAD_RADIUS, HELMET_RX, HELMET_RY, MIN_VISIBLE, MIN_VISOR_HALF, VISOR_ANGLE, VISOR_PROFILE_ANGLE, VISOR_RY, onRound, profileAmount, wrapYaw } from '@/character/render/geometry'
import { LAVENDER, OUTLINE, SCREEN_LIGHT, VISOR, VISOR_EDGE, WHITE, WHITE_SOFT } from '@/character/render/palette'

/**
 * Dibuja un ojo mareado, en espiral.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param cx - Columna del centro del ojo.
 * @param cy - Fila del centro del ojo.
 * @param side - Lado de la cara: -1 izquierdo, 1 derecho.
 * @param squeeze - Qué tan angosto se ve al girar la cabeza, de 0 a 1.
 * @param color - Color empaquetado.
 */
function drawDizzyEye(buffer: PixelBuffer, state: NovaState, cx: number, cy: number, side: -1 | 1, squeeze: number, color: number) {
  // Espiral que gira; cada ojo en sentido contrario, para que se vea bien mareada.
  const turns = 2.1
  const steps = 90
  const radiusX = 6 * squeeze
  for (let i = 0; i <= steps; i++) {
    const s = i / steps
    const angle = s * turns * Math.PI * 2 + state.time * 9 * side
    buffer.set(cx + Math.cos(angle) * radiusX * s, cy + Math.sin(angle) * 7 * s, color)
  }
}

/**
 * Dibuja un ojo; su forma expresa la emoción con el ceño y la sonrisa.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param cx - Columna del centro del ojo.
 * @param cy - Fila del centro del ojo.
 * @param side - Lado de la cara: -1 izquierdo, 1 derecho.
 * @param scale - Tamaño relativo del ojo.
 * @param outer - Color del borde.
 * @param inner - Color del centro.
 * @param squeeze - Qué tan angosto se ve al girar la cabeza, de 0 a 1.
 */
function drawEye(
  buffer: PixelBuffer,
  state: NovaState,
  cx: number,
  cy: number,
  side: -1 | 1,
  scale: number,
  outer: number,
  inner: number,
  squeeze: number,
) {
  // Tamaño final según la pose, el parpadeo y la voz.
  const { eyeSlant, eyeSmile } = state.pose
  const halfW = Math.max(1, state.pose.eyeWidth * scale * squeeze)
  const blink = state.blink > 0 ? 1 - Math.sin(state.blink * Math.PI) * 0.88 : 1
  const halfH = Math.max(1, (state.pose.eyeHeight * scale * blink * state.eyeTwitch * (1 + state.level * 0.05)) / 2)
  // La sonrisa se forma recortando la parte inferior del ojo con un círculo.
  const cutRadius = eyeSmile * halfW * 1.45
  const cutY = cy + halfH + cutRadius * 0.32

  for (let dy = -Math.ceil(halfH) - 1; dy <= Math.ceil(halfH) + 1; dy++) {
    for (let dx = -Math.ceil(halfW) - 1; dx <= Math.ceil(halfW) + 1; dx++) {
      const pill = Math.abs(dx / (halfW + 0.5)) ** 3 + Math.abs(dy / (halfH + 0.5)) ** 3
      if (pill > 1) continue
      // El ceño recorta la parte superior en diagonal: hacia dentro enojo, hacia fuera tristeza.
      const towardCenter = dx * -side
      const topLimit =
        eyeSlant >= 0
          ? -halfH + eyeSlant * (towardCenter + halfW)
          : -halfH + -eyeSlant * (halfW - towardCenter)
      if (dy < topLimit) continue
      if (cutRadius > 0 && Math.hypot(dx, cy + dy - cutY) < cutRadius) continue
      const edge = Math.abs(dx) > halfW - 0.8 || Math.abs(dy) > halfH - 1.2 || dy < topLimit + 1
      buffer.set(cx + dx, cy + dy, edge ? outer : inner)
    }
  }
}

/** El visor ya dibujado: dónde está y cómo saber si un pixel cae dentro. */
type Visor = { x: number; half: number; contains: (x: number, y: number) => boolean }

/** Hacia dónde miran los ojos, en pixeles; la boca los sigue. */
type Look = { x: number; y: number }

/**
 * Dibuja el casco, el visor, los ojos, la boca de luz y la gema.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 */
export function drawHead(buffer: PixelBuffer, state: NovaState, hx: number, hy: number) {
  const yaw = wrapYaw(state.headYaw)
  const turned = profileAmount(yaw)
  const narrow = drawHelmet(buffer, hx, hy, yaw, turned)
  const visor = drawVisor(buffer, hx, hy, yaw, turned, narrow)
  // De espaldas no hay cara que dibujar.
  if (!visor) return
  const look = drawEyes(buffer, state, hx, hy, yaw, turned, visor)
  drawMouth(buffer, state, hx, hy, yaw, look)
  drawGem(buffer, state, hx, hy, yaw)
}

/**
 * Dibuja el casco y su bisagra.
 *
 * @param buffer - Lienzo de destino.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param yaw - Giro de la cabeza, en radianes.
 * @param turned - Qué tanto se ve de perfil, de 0 a 1.
 * @returns Cuánto se angosta el casco al girar, para que el visor no se salga.
 */
function drawHelmet(buffer: PixelBuffer, hx: number, hy: number, yaw: number, turned: number): number {
  const direction = Math.sign(Math.sin(yaw))
  // Casco: contorno y tres tonos. Al girar se angosta y la luz se va hacia la cara, dejando la nuca
  // en sombra.
  const narrow = turned * 2.2
  const light = direction * turned * 1.6
  buffer.rounded(hx, hy, HELMET_RX + 1 - narrow, HELMET_RY + 1, 2.3, OUTLINE)
  buffer.rounded(hx, hy, HELMET_RX - narrow, HELMET_RY, 2.3, LAVENDER)
  buffer.rounded(hx - 0.4 + light, hy - 0.8, HELMET_RX - 1 - narrow, HELMET_RY - 1.1, 2.3, WHITE_SOFT)
  buffer.rounded(hx - 0.8 + light * 1.4, hy - 1.4, HELMET_RX - 2.2 - narrow, HELMET_RY - 2.2, 2.3, WHITE)

  // Bisagra del casco: el aro pequeño que se ve de perfil, atrás de la cara.
  const hinge = onRound(HEAD_RADIUS, -direction * (Math.PI / 2 + 0.3) + yaw)
  if (turned > 0.5 && hinge.facing > 0.4 && Math.cos(yaw) > -0.2) {
    buffer.disc(hx + hinge.x, hy - 8, 2.6, OUTLINE)
    buffer.disc(hx + hinge.x, hy - 8, 1.5, WHITE_SOFT)
  }
  return narrow
}

/**
 * Dibuja el visor oscuro, recorrido hacia donde mira; llega hasta la orilla del casco y no más.
 *
 * @param buffer - Lienzo de destino.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param yaw - Giro de la cabeza, en radianes.
 * @param turned - Qué tanto se ve de perfil, de 0 a 1.
 * @param narrow - Cuánto se angostó el casco.
 * @returns El visor, o `null` si de espaldas ya no se ve.
 */
function drawVisor(buffer: PixelBuffer, hx: number, hy: number, yaw: number, turned: number, narrow: number): Visor | null {
  const helmetEdge = HELMET_RX - 3.4 - narrow
  const visorAngle = VISOR_ANGLE + turned * VISOR_PROFILE_ANGLE
  const visorFrom = Math.max(-helmetEdge, onRound(HEAD_RADIUS, Math.max(-Math.PI / 2, Math.min(Math.PI / 2, yaw - visorAngle))).x)
  const visorTo = Math.min(helmetEdge, onRound(HEAD_RADIUS, Math.max(-Math.PI / 2, Math.min(Math.PI / 2, yaw + visorAngle))).x)
  const visorX = hx + (visorFrom + visorTo) / 2
  const visorHalf = (visorTo - visorFrom) / 2
  if (visorHalf < MIN_VISOR_HALF) return null

  buffer.rounded(visorX, hy + 1.5, visorHalf, VISOR_RY, 2.7, VISOR_EDGE)
  buffer.rounded(visorX, hy + 1.5, visorHalf - 1, VISOR_RY - 1, 2.7, VISOR)
  // Un pixel está dentro si cae en la misma forma redondeada del visor, un poco más chica.
  const contains = (x: number, y: number) =>
    Math.abs((x - visorX) / (visorHalf - 1.5)) ** 2.8 + Math.abs((y - hy - 1.5) / (VISOR_RY - 1.5)) ** 2.8 <= 1
  return { x: visorX, half: visorHalf, contains }
}

/**
 * Dibuja los ojos con su resplandor y lo que cada emoción añade dentro del visor.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param yaw - Giro de la cabeza, en radianes.
 * @param turned - Qué tanto se ve de perfil, de 0 a 1.
 * @param visor - El visor donde van.
 * @returns Hacia dónde miran, para que la boca los siga.
 */
function drawEyes(buffer: PixelBuffer, state: NovaState, hx: number, hy: number, yaw: number, turned: number, visor: Visor): Look {
  const { pose } = state
  const outerColor = pack(pose.eyeOuter)
  const innerColor = pack(pose.eyeInner)
  // Los ojos se desplazan hacia donde mira; con curiosidad, la cara se ladea.
  const eyeX = Math.round(state.lookX * 3.2 * (1 - turned * 0.5))
  const eyeY = Math.round(state.lookY * 2.4)
  const tilt = Math.round(state.feel.curious * 3)
  const left = onRound(HEAD_RADIUS, yaw * FACE_TURN - EYE_ANGLE)
  const right = onRound(HEAD_RADIUS, yaw * FACE_TURN + EYE_ANGLE)
  const eyes = [
    { side: -1 as const, x: hx + left.x + eyeX, y: hy + 1 + eyeY + tilt, facing: left.facing, scale: 1 },
    { side: 1 as const, x: hx + right.x + eyeX, y: hy + 1 + eyeY - tilt, facing: right.facing, scale: pose.eyeRightScale },
  ].filter((eye) => eye.facing > MIN_VISIBLE)

  // Resplandor de los ojos, limitado para que no se salga del visor.
  for (const eye of eyes) {
    for (let dy = -9; dy <= 9; dy++) {
      for (let dx = -8; dx <= 8; dx++) {
        const x = eye.x + dx
        const y = eye.y + dy
        const distance = Math.hypot(dx / 8, dy / 9)
        if (visor.contains(x, y) && distance < 1) {
          buffer.blend(x, y, pose.eyeOuter, (Math.ceil((1 - distance) * 3) / 3) * (0.2 + state.level * 0.15))
        }
      }
    }
  }

  drawVisorFeelings(buffer, state, visor.x, hy, visor.contains, eyes.map((eye) => [eye.x, eye.y] as const))

  for (const eye of eyes) {
    if (state.dizzy > 0.25) drawDizzyEye(buffer, state, eye.x, eye.y, eye.side, eye.facing, innerColor)
    else drawEye(buffer, state, eye.x, eye.y, eye.side, eye.scale, outerColor, innerColor, eye.facing)
  }
  return { x: eyeX, y: eyeY }
}

/**
 * Dibuja la boca de luz: solo existe mientras habla.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param yaw - Giro de la cabeza, en radianes.
 * @param look - Hacia dónde miran los ojos.
 */
function drawMouth(buffer: PixelBuffer, state: NovaState, hx: number, hy: number, yaw: number, look: Look) {
  if (state.level <= 0.06) return
  const innerColor = pack(state.pose.eyeInner)
  const mouthW = 2 + Math.round(state.level * 2.5)
  const mouthH = 1 + Math.round(state.level * 3.4)
  const mouthX = hx + onRound(HEAD_RADIUS, yaw * FACE_TURN).x + look.x
  const mouthY = hy + 9 + look.y
  for (let dy = 0; dy < mouthH; dy++) {
    const width = dy === 0 || dy === mouthH - 1 ? mouthW - 1 : mouthW
    for (let dx = -width; dx <= width; dx++) buffer.set(mouthX + dx, mouthY + dy, innerColor)
  }
}

/**
 * Dibuja la gema de la frente: brilla más cuando habla.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param yaw - Giro de la cabeza, en radianes.
 */
function drawGem(buffer: PixelBuffer, state: NovaState, hx: number, hy: number, yaw: number) {
  const { pose } = state
  const gem = onRound(HEAD_RADIUS - 1, yaw * GEM_TURN)
  if (gem.facing < MIN_VISIBLE) return
  const gemX = hx + gem.x
  // Sigue la curva del casco: de lado baja junto con la orilla, en vez de quedarse flotando.
  const gemY = hy - HELMET_RY * (1 - Math.min(1, Math.abs(gem.x) / (HELMET_RX + 1)) ** 2.3) ** (1 / 2.3)
  const radius = 6
  const bright = 0.35 + state.level * 0.65
  buffer.glow(gemX, gemY, 11 + state.level * 6, pose.ramp.light, 0.34 + state.level * 0.4, 3)
  // Colores de sus facetas: la luz cambia con la voz.
  const gemLight = pack(mix(pose.ramp.mid, pose.ramp.core, bright))
  const gemMid = pack(pose.ramp.deep)
  const gemDark = pack(pose.ramp.back)
  // Rombo con contorno; cada cuadrante es una faceta con su propio tono.
  for (let dy = -radius - 1; dy <= radius + 1; dy++) {
    for (let dx = -radius; dx <= radius; dx++) {
      // De lado se angosta porque va pegado a la frente, pero sin volverse una punta delgada.
      const shape = (Math.abs(dx) / Math.max(gem.facing, 0.75)) * 1.25 + Math.abs(dy)
      if (shape > radius + 1) continue
      let color = gemDark
      if (shape <= radius) {
        color = dx < 0 ? (dy < 0 ? gemLight : gemMid) : dy < 0 ? gemMid : gemDark
        if (shape <= 1.5) color = gemLight
      } else {
        color = OUTLINE
      }
      buffer.set(gemX + dx, gemY + dy, color)
    }
  }
}

/**
 * Dibuja lo que cada emoción añade dentro del visor: lágrimas o sombras.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna del centro del visor.
 * @param hy - Fila de la cabeza.
 * @param inVisor - Indica si un punto cae dentro del visor.
 * @param eyes - Posición de cada ojo visible.
 */
function drawVisorFeelings(
  buffer: PixelBuffer,
  state: NovaState,
  hx: number,
  hy: number,
  inVisor: (x: number, y: number) => boolean,
  eyes: ReadonlyArray<readonly [number, number]>,
) {
  const { feel, time } = state

  // Asustada: líneas de sombra que caen desde arriba del visor.
  if (feel.afraid > 0.2) {
    for (let x = hx - 14; x <= hx + 14; x += 3) {
      const length = 4 + ((x * 7) % 5)
      for (let i = 0; i < length; i++) {
        const y = hy - 12 + i
        if (inVisor(x, y)) buffer.blend(x, y, hex('#6A7BD8'), feel.afraid * 0.75 * (1 - i / length))
      }
    }
  }

  // Buscando: el texto de la pantalla se refleja en el visor y va subiendo.
  if (state.typing > 0.2) {
    for (let line = 0; line < 3; line++) {
      const y = hy + 12 - Math.floor((time * 7 + line * 4) % 12)
      const width = 5 + ((line * 5 + Math.floor(time * 2)) % 8)
      for (let x = hx - 10; x <= hx - 10 + width * 2; x++) {
        if (inVisor(x, y)) buffer.blend(x, y, SCREEN_LIGHT, state.typing * 0.28)
      }
    }
  }

  for (const [eyeX, eyeY] of eyes) {
    // Triste: una lágrima baja por el visor desde cada ojo.
    if (feel.sad > 0.2) {
      for (let y = eyeY + 4; y <= hy + 13; y++) {
        // Módulo siempre positivo: con `%` solo, el resto se vuelve negativo con el tiempo y la
        // lágrima queda como una línea fija.
        const phase = (((y * 0.3 - time * 3 + eyeX) % 2) + 2) % 2
        const falling = phase < 0.8
        if (inVisor(eyeX, y) && falling) buffer.blend(eyeX, y, hex('#A6DCFF'), Math.min(1, feel.sad * 1.5))
      }
    }
  }
}
