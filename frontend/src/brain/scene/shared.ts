/** Constantes, tipos y utilidades que comparte la escena del cerebro. */

import type { ForceLink, ForceNode } from 'd3-force-3d'
import * as THREE from 'three'
import type { BrainMemory } from '../../connection/protocol'
import type { Emotion } from '../../character/emotions'

/** Cuánto dura encendido un recuerdo después de que Nova lo usa. */
export const RECALL_GLOW_MS = 8000
/** Cada cuánto dispara una neurona encendida. */
export const RECALL_SPIKE_MS = 320
/** Cada cuánto hay un impulso espontáneo, para que el cerebro se vea vivo. */
export const AMBIENT_SPIKE_MS = 420
/** Cuánto tarda en crecer una neurona o un axón nuevo. */
export const GROWTH_MS = 1100

export const SOMA_RADIUS = 3
export const IMPORTANCE_RADIUS = 4.5
export const LABEL_CHARS = 26
/** Hasta cuántas neuronas se muestran todos los textos, sin importar qué tan lejos estén. */
export const FEW_NEURONS = 12
export const MAX_SPIKES = 128
export const NIGHT_COLOR = '#060820'
export const TISSUE_COLOR = '#8ba0ff'
export const TISSUE_NEURONS = 260
export const TISSUE_MIN_RADIUS = 120

/** Color de cada emoción, el mismo tono de las llamas de Nova. */
export const EMOTION_COLORS: Record<Emotion, string> = {
  neutral: '#8ba0ff',
  happy: '#ffd66b',
  sad: '#5b7fc2',
  angry: '#f0512d',
  surprised: '#cfeaff',
  curious: '#58b8ff',
  afraid: '#a7b4e8',
  worried: '#5a92b8',
  stressed: '#e8a94a',
  frustrated: '#d2763c',
}

/** Posición de una neurona en la simulación de fuerzas. */
export type LayoutNode = ForceNode & { id: number; radius: number }
/** Conexión de la simulación de fuerzas. */
export type LayoutLink = ForceLink<LayoutNode> & { strength: number }

/** Una neurona dibujada: un recuerdo con su cuerpo y sus dendritas. */
export type Neuron = {
  memory: BrainMemory
  appearance: string
  layout: LayoutNode
  radius: number
  born: number
  group: THREE.Group
  soma: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>
  dendrites: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>
}

/** Un axón dibujado: une dos neuronas con un tubo curvo. */
export type Axon = {
  source: number
  target: number
  strength: number
  born: number
  curve: THREE.Curve<THREE.Vector3>
  mesh: THREE.Mesh<THREE.TubeGeometry, THREE.MeshBasicMaterial>
}

/** Un impulso eléctrico que viaja por un axón o por el tejido de fondo. */
export type Spike = {
  curve: THREE.Curve<THREE.Vector3>
  progress: number
  speed: number
  size: number
}

/**
 * Crea un generador de números aleatorios repetible, para que cada recuerdo
 * conserve la misma forma cada vez que se abre el cerebro.
 *
 * @param seed - Semilla.
 * @returns Función que devuelve un número entre 0 y 1.
 */
export function seededRandom(seed: number): () => number {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state)
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * Crea una dirección al azar.
 *
 * @param random - Generador de números aleatorios.
 * @returns Vector de longitud 1.
 */
export function randomDirection(random: () => number): THREE.Vector3 {
  const z = random() * 2 - 1
  const angle = random() * Math.PI * 2
  const ring = Math.sqrt(1 - z * z)
  return new THREE.Vector3(ring * Math.cos(angle), ring * Math.sin(angle), z)
}

/**
 * Busca la emoción más fuerte de un recuerdo, que define su color.
 *
 * @param memory - Recuerdo.
 * @returns La emoción dominante; `neutral` si Nova estaba en calma.
 */
export function dominantEmotion(memory: BrainMemory): Emotion {
  return [...memory.emotions.components].sort((a, b) => b.intensity - a.intensity)[0]?.name ?? 'neutral'
}

/** Recorre otra curva en sentido contrario, para que un impulso salga de cualquiera de sus extremos. */
export class ReversedCurve extends THREE.Curve<THREE.Vector3> {
  private readonly curve: THREE.Curve<THREE.Vector3>

  /**
   * Crea la curva invertida.
   *
   * @param curve - Curva original.
   */
  constructor(curve: THREE.Curve<THREE.Vector3>) {
    super()
    this.curve = curve
  }

  /**
   * Calcula un punto de la curva.
   *
   * @param t - Avance, de 0 a 1.
   * @param target - Vector donde se guarda el resultado.
   * @returns El punto.
   */
  getPoint(t: number, target = new THREE.Vector3()): THREE.Vector3 {
    return this.curve.getPoint(1 - t, target)
  }
}
