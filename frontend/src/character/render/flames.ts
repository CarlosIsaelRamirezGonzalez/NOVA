/** El pelo de Nova: llamas que cambian de color y de forma con lo que siente. */

import { hex, pack, PixelBuffer } from '@/character/pixelBuffer'
import { type NovaState } from '@/character/novaState'
import { HEAD_RADIUS, HELMET_RX, HELMET_RY, NAPE_BASE_Y, NAPE_FULL_AT, NAPE_PETALS, NAPE_STARTS_AT, onRound } from '@/character/render/geometry'

/**
 * Una lengua de fuego, medida desde el centro de la cabeza.
 *
 * `bend` es cuánto serpentea, con signo; `width`, su ancho máximo; `glow`, si lleva la veta
 * clara de las lenguas más altas.
 */
type Flame = {
  baseX: number
  baseY: number
  tipX: number
  tipY: number
  bend: number
  width: number
  seed: number
  glow: boolean
}

// Copiadas de la hoja del personaje, de atrás hacia adelante: abajo unas hojas delgadas, luego las
// lenguas de los lados, y al final las de arriba. Cada punta remata curvándose, no en línea recta.
const FLAMES: Flame[] = [
  { baseX: -15, baseY: 16, tipX: -35, tipY: 12, bend: -0.1, width: 3.6, seed: 0, glow: false },
  { baseX: 15, baseY: 16, tipX: 36, tipY: 14, bend: 0.1, width: 3.6, seed: 0.9, glow: false },
  { baseX: -20, baseY: 8, tipX: -40, tipY: -6, bend: 0.1, width: 6, seed: 1.7, glow: false },
  { baseX: 21, baseY: 9, tipX: 42, tipY: 1, bend: -0.13, width: 6, seed: 2.6, glow: false },
  { baseX: -22, baseY: -6, tipX: -33, tipY: -28, bend: 0.16, width: 8, seed: 3.4, glow: false },
  { baseX: 22, baseY: -5, tipX: 44, tipY: -19, bend: -0.2, width: 8, seed: 4.3, glow: false },
  { baseX: 19, baseY: -13, tipX: 32, tipY: -33, bend: -0.2, width: 8.5, seed: 5.1, glow: false },
  { baseX: -20, baseY: -17, tipX: -19, tipY: -44, bend: 0.2, width: 9, seed: 5.9, glow: false },
  { baseX: 9, baseY: -18, tipX: 26, tipY: -43, bend: -0.2, width: 10, seed: 6.7, glow: true },
  { baseX: -9, baseY: -19, tipX: -7, tipY: -36, bend: 0.1, width: 9, seed: 7.6, glow: true },
  { baseX: -2, baseY: -20, tipX: 11, tipY: -62, bend: -0.17, width: 10, seed: 8.4, glow: true },
]
// Cuánto se recargan hacia la nuca las de arriba al girar; las de los lados ya van hacia allá.
const FLAME_LEAN = 0.45
const FLAME_FULLNESS = 1.32
const FLAME_HIGHLIGHTS = [hex('#CA83F9'), hex('#FFFFFF'), hex('#FEE7C5')]

/**
 * Calcula un punto de una lengua, ya girada junto con la cabeza. De frente se ve abierta; de
 * perfil, todas salen hacia la nuca; de espaldas, se ve como en un espejo.
 *
 * @param flame - Lengua que se dibuja.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param s - Avance a lo largo de la lengua, de 0 (base) a 1 (punta).
 * @returns La posición del punto.
 */
function flamePoint(flame: Flame, state: NovaState, hx: number, hy: number, s: number) {
  const { pose } = state
  const growth = pose.hairLength * (1 + state.level * 0.14)
  const dx = (flame.tipX - flame.baseX) * growth
  const dy = (flame.tipY - flame.baseY) * growth
  const length = Math.hypot(dx, dy)

  // Serpentea a lo largo y remata en un gancho; el viento y la emoción la mueven más en la punta.
  const wave = flame.bend * length * (Math.sin(s * Math.PI * 1.75) * 0.7 + s * s * s * 0.55)
  const sway = Math.sin(state.hairPhase * 4.2 + flame.seed - s * 3.4) * pose.hairWild * 2.8 * s * s
  const flick = Math.sin(state.hairPhase * 9 + flame.seed * 2.1) * pose.hairWild * 1.1 * s * s * s
  const droop = pose.hairDroop * length * 0.7 * s * s
  const faceX = flame.baseX + dx * s + (-dy / length) * wave + sway
  const faceY = flame.baseY + dy * s + (dx / length) * wave + droop + flick

  // Gira alrededor del eje vertical de la cabeza.
  const towardNape = Math.abs(faceX) + FLAME_LEAN * Math.max(0, -faceY)
  const windX = Math.max(-16, Math.min(16, -state.grabVx * 0.022)) * state.grabbed * s * s
  const windY = Math.max(-8, Math.min(8, -state.grabVy * 0.012)) * state.grabbed * s * s
  return {
    x: hx + faceX * Math.cos(state.flameYaw) - towardNape * Math.sin(state.flameYaw) + windX,
    y: hy + faceY + windY,
  }
}

/**
 * Calcula el radio de una lengua: gorda cerca de la base y con una punta larga y fina.
 *
 * @param flame - Lengua que se dibuja.
 * @param state - Estado de la animación.
 * @param s - Avance a lo largo de la lengua.
 * @returns El radio en píxeles.
 */
function flameRadius(flame: Flame, state: NovaState, s: number) {
  const ripple = 1 + 0.1 * Math.sin(s * 11 + flame.seed * 3 - state.hairPhase * 6)
  return flame.width * FLAME_FULLNESS * Math.sin(Math.PI * s ** 0.56) ** 1.5 * ripple
}

/**
 * Pinta una capa de color sobre una lengua, desde la base hasta donde indique `end`.
 *
 * @param buffer - Lienzo de destino.
 * @param flame - Lengua que se dibuja.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 * @param color - Color empaquetado.
 * @param widthScale - Fracción del ancho de la lengua.
 * @param end - Hasta qué parte de la lengua llega.
 * @param extra - Píxeles que se agregan al radio, para el borde.
 * @param shift - Cuánto se recorre la capa hacia arriba y a la izquierda, para dar volumen.
 */
function paintFlame(
  buffer: PixelBuffer,
  flame: Flame,
  state: NovaState,
  hx: number,
  hy: number,
  color: number,
  widthScale: number,
  end: number,
  extra: number,
  shift: number,
) {
  const samples = Math.ceil(Math.hypot(flame.tipX - flame.baseX, flame.tipY - flame.baseY) * 1.5)
  for (let i = 0; i <= samples; i++) {
    const s = i / samples
    if (s > end) break
    const point = flamePoint(flame, state, hx, hy, s)
    const radius = flameRadius(flame, state, s) * widthScale + extra * (1 - s * 0.5)
    if (radius > 0.15) buffer.disc(point.x - shift, point.y - shift, radius, color)
  }
}

/**
 * Dibuja todas las lenguas: primero la silueta y luego, capa por capa, su interior más claro.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 */
export function drawFlames(buffer: PixelBuffer, state: NovaState, hx: number, hy: number) {
  const { ramp } = state.pose
  const back = pack(ramp.back)
  const deep = pack(ramp.deep)
  const mid = pack(ramp.mid)
  const light = pack(ramp.light)
  const core = pack(ramp.core)

  // Primero las que quedan del otro lado de la cabeza, y encima las más cercanas.
  const depth = (flame: Flame) => -flame.baseX * Math.sin(state.flameYaw)
  const ordered = [...FLAMES].sort((a, b) => depth(a) - depth(b))

  // Un fondo llena los huecos junto a la cabeza: el fuego se ve como una sola masa.
  const massX = hx - Math.sin(state.flameYaw) * 15
  buffer.rounded(massX, hy - 12, 24, 20, 2.2, deep)

  for (const flame of ordered) paintFlame(buffer, flame, state, hx, hy, back, 1, 1, 0.7, 0)
  for (const flame of ordered) {
    paintFlame(buffer, flame, state, hx, hy, deep, 1, 1, 0, 0)
    paintFlame(buffer, flame, state, hx, hy, mid, 0.62, 0.86, 0, 0.6)
    paintFlame(buffer, flame, state, hx, hy, light, 0.25, 0.6, 0, 0.8)
    if (flame.glow) paintFlame(buffer, flame, state, hx, hy, core, 0.13, 0.55, 0, 0.8)

    // Unos brillos sueltos sobre el fuego, que cambian de lugar con su movimiento.
    for (let spot = 0; spot < 3; spot++) {
      const s = 0.3 + spot * 0.2 + Math.sin(state.hairPhase * 2 + flame.seed + spot) * 0.04
      const point = flamePoint(flame, state, hx, hy, s)
      const side = Math.sin(flame.seed * 5 + spot * 2.3) * flameRadius(flame, state, s) * 0.45
      buffer.set(point.x + side, point.y, pack(FLAME_HIGHLIGHTS[(spot + Math.round(flame.seed)) % 3]))
    }
  }
}

/**
 * Dibuja las llamas que cubren la nuca: de espaldas no se ve el casco, solo fuego. Van apareciendo
 * desde el lado de atrás conforme gira, y se juntan al centro cuando queda de espaldas.
 *
 * @param buffer - Lienzo de destino.
 * @param state - Estado de la animación.
 * @param hx - Columna de la cabeza.
 * @param hy - Fila de la cabeza.
 */
export function drawNapeFlames(buffer: PixelBuffer, state: NovaState, hx: number, hy: number) {
  const nape = onRound(HEAD_RADIUS, state.headYaw - Math.PI)
  if (nape.facing <= NAPE_STARTS_AT) return

  const { ramp, hairLength } = state.pose
  const shown = Math.min(1, (nape.facing - NAPE_STARTS_AT) / (NAPE_FULL_AT - NAPE_STARTS_AT))
  if (shown < 0.45) return
  const centerX = hx + nape.x * 0.3
  const baseY = hy + NAPE_BASE_Y

  // Pinta un pétalo de la nuca con un color, un ancho y un largo dados.
  const paint = (petal: (typeof NAPE_PETALS)[number], color: number, widthScale: number, end: number, extra: number) => {
    const length = petal.length * hairLength * (1 + state.level * 0.14) * (0.35 + shown * 0.65)
    const samples = Math.ceil(petal.length * 1.1)
    for (let i = 0; i <= samples; i++) {
      const s = i / samples
      if (s > end) break
      const sway = Math.sin(state.hairPhase * 4.2 + petal.seed - s * 3.4) * state.pose.hairWild * 2.6 * s * s
      const droop = state.pose.hairDroop * length * 0.55 * s * s
      const x = centerX + (Math.sin(petal.angle) * length * s + sway) * shown
      const y = baseY - Math.cos(petal.angle) * length * s + droop
      const ripple = 1 + 0.13 * Math.sin(s * 11 + petal.seed * 3 - state.hairPhase * 6)
      const radius = petal.width * Math.sin(Math.PI * s ** 0.56) ** 1.4 * ripple * widthScale * Math.max(0.3, shown) + extra
      if (radius > 0.15) buffer.disc(x, y, radius, color)
    }
  }

  // Una silueta común y luego hoja por hoja, de los lados al centro: se enciman como escamas, y
  // solo las del centro llevan el tono más claro.
  buffer.rounded(centerX, hy - 1, Math.max(1, shown * HELMET_RX), HELMET_RY + 1, 2.45, pack(ramp.deep))
  for (const petal of NAPE_PETALS) paint(petal, pack(ramp.back), 1, 1, 0.6)
  for (const petal of NAPE_PETALS) {
    paint(petal, pack(ramp.deep), 1, 1, 0)
    paint(petal, pack(ramp.mid), 0.68, 0.84, 0)
    if (Math.abs(petal.angle) < 0.5) paint(petal, pack(ramp.light), 0.3, 0.6, 0)
  }
}
