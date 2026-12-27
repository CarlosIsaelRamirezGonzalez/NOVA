/**
 * Huella exacta de la animación de Nova: si un solo pixel cambia, estas pruebas fallan.
 *
 * Cada escena simula a Nova cuadro por cuadro con el azar fijo, la dibuja y guarda una huella de los
 * pixeles. Sirven para reorganizar `novaState`, `renderNova` y `emotions` sin cambiar lo que se ve.
 */

import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import type { Activity, EmotionBlend } from '@/character/emotions'
import { createNovaState, flinch, poke, showBack, soothe, startDance, startSpin, startWave, stepNova, type NovaInput, type NovaState } from '@/character/novaState'
import { PixelBuffer } from '@/character/pixelBuffer'
import { renderNova } from '@/character/renderNova'

const FRAME_SECONDS = 1 / 30
const FRAMES = 150
// Cada cuántos cuadros se guarda la huella.
const SAMPLE_EVERY = 5

/** Imagen en memoria, como la del navegador, para dibujar en Node. */
class TestImageData {
  readonly data: Uint8ClampedArray
  readonly width: number
  readonly height: number

  /**
   * Reserva los pixeles.
   *
   * @param width - Ancho en pixeles.
   * @param height - Alto en pixeles.
   */
  constructor(width: number, height: number) {
    this.width = width
    this.height = height
    this.data = new Uint8ClampedArray(width * height * 4)
  }
}

/**
 * Azar con semilla: siempre da la misma secuencia de números.
 *
 * @param seed - Semilla.
 * @returns Una función que imita `Math.random`.
 */
function seededRandom(seed: number): () => number {
  let value = seed >>> 0
  return () => {
    value = (value + 0x6d2b79f5) >>> 0
    let mixed = Math.imul(value ^ (value >>> 15), 1 | value)
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * Huella corta de los pixeles (FNV-1a).
 *
 * @param data - Pixeles de la imagen.
 * @returns La huella en hexadecimal.
 */
function fingerprint(data: Uint8ClampedArray): string {
  let hash = 0x811c9dc5
  for (const byte of data) {
    hash ^= byte
    hash = Math.imul(hash, 0x01000193) >>> 0
  }
  return hash.toString(16).padStart(8, '0')
}

/** Lo que cambia de una escena a otra. */
type Scene = {
  blend: EmotionBlend
  activity?: Activity
  level?: (frame: number) => number
  grab?: (frame: number) => NovaInput['grab']
  pointer?: { x: number; y: number } | null
  // Acciones en cuadros concretos, como empezar a bailar.
  actions?: Record<number, (state: NovaState) => void>
}

const STILL: NovaInput['grab'] = { held: false, vx: 0, vy: 0, heading: null }

/**
 * Simula y dibuja una escena completa.
 *
 * @param scene - La escena.
 * @returns Las huellas de los cuadros muestreados y el estado final resumido.
 */
function play(scene: Scene): string[] {
  vi.spyOn(Math, 'random').mockImplementation(seededRandom(7))
  const state = createNovaState()
  const buffer = new PixelBuffer(160)
  const prints: string[] = []
  for (let frame = 0; frame < FRAMES; frame++) {
    scene.actions?.[frame]?.(state)
    stepNova(state, {
      dt: FRAME_SECONDS,
      blend: scene.blend,
      activity: scene.activity ?? 'idle',
      level: scene.level?.(frame) ?? 0,
      pointer: scene.pointer ?? null,
      lookAtInput: false,
      reducedMotion: false,
      grab: scene.grab?.(frame) ?? STILL,
      excitement: Math.max(0, ...scene.blend.filter((item) => item.name === 'happy' || item.name === 'surprised').map((item) => item.intensity)),
    })
    renderNova(buffer, state)
    if (frame % SAMPLE_EVERY === 0) prints.push(fingerprint(buffer.image.data))
  }
  prints.push(`x=${state.x.toFixed(4)} y=${state.y.toFixed(4)} emotion=${state.emotion} particles=${state.particles.length}`)
  return prints
}

describe('la animación de Nova', () => {
  beforeEach(() => {
    vi.stubGlobal('ImageData', TestImageData)
  })
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  test('tranquila, sin hacer nada', () => {
    expect(play({ blend: [] })).toMatchSnapshot()
  })
  test('feliz y hablando, con la boca al ritmo de la voz', () => {
    expect(play({ blend: [{ name: 'happy', intensity: 0.8 }], activity: 'speaking', level: (frame) => Math.abs(Math.sin(frame / 3)) })).toMatchSnapshot()
  })
  test('pensando y buscando con la compu', () => {
    expect(play({ blend: [{ name: 'curious', intensity: 0.6 }], activity: 'searching' })).toMatchSnapshot()
  })
  test('emociones fuertes mezcladas', () => {
    expect(play({ blend: [{ name: 'angry', intensity: 0.7 }, { name: 'frustrated', intensity: 0.5 }] })).toMatchSnapshot()
    expect(play({ blend: [{ name: 'sad', intensity: 0.6 }, { name: 'afraid', intensity: 0.4 }] })).toMatchSnapshot()
    expect(play({ blend: [{ name: 'surprised', intensity: 0.9 }, { name: 'worried', intensity: 0.3 }, { name: 'stressed', intensity: 0.4 }] })).toMatchSnapshot()
  })
  test('saluda, baila, gira, enseña la espalda, se sobresalta y se calma', () => {
    const blend: EmotionBlend = [{ name: 'happy', intensity: 0.9 }]
    expect(play({ blend, actions: { 5: startWave, 40: startDance, 90: startSpin, 120: showBack } })).toMatchSnapshot()
    expect(play({ blend: [{ name: 'angry', intensity: 0.8 }], actions: { 10: poke, 30: flinch, 60: soothe } })).toMatchSnapshot()
  })
  test('la cargan, la sacuden hasta marearla y mira al cursor', () => {
    // La sacuden de un lado a otro, rápido, durante los primeros 80 cuadros.
    const shaking = (frame: number): NovaInput['grab'] => ({ held: frame < 80, vx: frame % 4 < 2 ? 900 : -900, vy: 120, heading: null })
    expect(play({ blend: [], grab: shaking, pointer: { x: 20, y: 30 } })).toMatchSnapshot()
    // Vuela hacia la derecha y un poco hacia arriba, a partir del cuadro 20.
    const flying = (frame: number): NovaInput['grab'] => ({ held: false, vx: 0, vy: 0, heading: frame > 20 ? { x: 1, y: -0.3 } : null })
    expect(play({ blend: [{ name: 'neutral', intensity: 0.5 }], grab: flying })).toMatchSnapshot()
  })
})
