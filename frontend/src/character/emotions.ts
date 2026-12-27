/** Emociones de Nova y la pose que corresponde a cada una. */

import { mix, type RGB } from '@/character/pixelBuffer'
import { POSES } from '@/character/poses'

/** Emociones disponibles; coinciden con las que envía el backend. */
export const EMOTIONS = [
  'neutral',
  'happy',
  'sad',
  'angry',
  'surprised',
  'curious',
  'afraid',
  'worried',
  'stressed',
  'frustrated',
] as const
/** Una de las emociones de Nova. */
export type Emotion = (typeof EMOTIONS)[number]

/** Una emoción y su fuerza, de 0 a 1. */
export type EmotionComponent = {
  name: Emotion
  intensity: number
}

/** Emociones sentidas a la vez; una lista vacía significa calma. */
export type EmotionBlend = EmotionComponent[]

/** Lo que está haciendo Nova en este momento. */
export type Activity = 'idle' | 'listening' | 'thinking' | 'speaking' | 'searching' | 'reading' | 'writing' | 'browsing'

/** Nombre de cada emoción tal como se muestra en la interfaz. */
export const EMOTION_LABELS: Record<Emotion, string> = {
  neutral: 'Tranquila',
  happy: 'Feliz',
  sad: 'Triste',
  angry: 'Enojada',
  surprised: 'Sorprendida',
  curious: 'Curiosa',
  afraid: 'Asustada',
  worried: 'Preocupada',
  stressed: 'Estresada',
  frustrated: 'Frustrada',
}

/** Escala de colores de las llamas, de la capa más oscura a la más brillante. */
export type FlameRamp = {
  back: RGB
  deep: RGB
  mid: RGB
  light: RGB
  core: RGB
}

/** Todos los parámetros que definen cómo se ve y se mueve Nova en una emoción. */
export type Pose = {
  armLeft: number // radianes desde "colgando": 0 abajo, PI arriba
  armRight: number
  hairLength: number
  hairDroop: number
  hairSpeed: number
  hairWild: number
  bobHeight: number
  bobSpeed: number
  lift: number // negativo sube, positivo baja
  eyeWidth: number
  eyeHeight: number
  eyeSlant: number // positivo: ceño hacia dentro; negativo: caído hacia fuera
  eyeSmile: number
  eyeRightScale: number
  shake: number
  ramp: FlameRamp
  eyeOuter: RGB
  eyeInner: RGB
  sparkleRate: number
  cursorAttraction: number // 1 se acerca al cursor; negativo se aleja de él
  bodyStretch: number // 1 normal; menos de 1 encoge el cuerpo
  headSink: number // píxeles que la cabeza se hunde entre los hombros
}

const MIN_LABEL_INTENSITY = 0.2
const MAX_LABELS = 3
// Por debajo de 1 realza las intensidades medias: una tristeza de 0.3 ya se nota.
const PERCEIVED_INTENSITY_EXPONENT = 0.6

/** Campos de la pose que se mezclan como números. */
export const NUMERIC_POSE_KEYS = [
  'armLeft',
  'armRight',
  'hairLength',
  'hairDroop',
  'hairSpeed',
  'hairWild',
  'bobHeight',
  'bobSpeed',
  'lift',
  'eyeWidth',
  'eyeHeight',
  'eyeSlant',
  'eyeSmile',
  'eyeRightScale',
  'shake',
  'sparkleRate',
  'cursorAttraction',
  'bodyStretch',
  'headSink',
] as const

/**
 * Reparte el peso entre las emociones; lo que no ocupan queda como calma.
 *
 * @param blend - Emociones sentidas.
 * @returns Cada emoción con su peso, incluida la calma; los pesos suman 1.
 */
export function blendWeights(blend: EmotionBlend): EmotionComponent[] {
  // Convierte la intensidad en lo que se percibe a simple vista.
  const perceived = blend.map((item) => ({
    name: item.name,
    intensity: item.intensity ** PERCEIVED_INTENSITY_EXPONENT,
  }))
  const total = perceived.reduce((sum, item) => sum + item.intensity, 0)

  // Si las emociones superan 1 entre todas, se normalizan y la calma desaparece.
  const scale = total > 1 ? 1 / total : 1
  const weights = perceived.map((item) => ({ name: item.name, intensity: item.intensity * scale }))
  weights.push({ name: 'neutral', intensity: Math.max(0, 1 - total * scale) })
  return weights
}

/**
 * Combina las poses de varias emociones según su peso.
 *
 * @param blend - Emociones sentidas.
 * @returns Una pose intermedia entre todas ellas.
 */
export function blendPoses(blend: EmotionBlend): Pose {
  const weights = blendWeights(blend)
  const result: Pose = { ...POSES.neutral }

  // Promedia cada parámetro numérico.
  for (const key of NUMERIC_POSE_KEYS) {
    result[key] = weights.reduce((sum, item) => sum + POSES[item.name][key] * item.intensity, 0)
  }

  /**
   * Promedia un color de todas las poses.
   *
   * @param pick - Selecciona el color dentro de una pose.
   * @returns El color promedio.
   */
  const mixColor = (pick: (pose: Pose) => RGB): RGB => {
    let color = pick(POSES.neutral)
    let accumulated = 0
    for (const item of weights) {
      accumulated += item.intensity
      if (accumulated > 0) color = mix(color, pick(POSES[item.name]), item.intensity / accumulated)
    }
    return color
  }

  // Promedia los colores de las llamas y de los ojos.
  result.ramp = {
    back: mixColor((pose) => pose.ramp.back),
    deep: mixColor((pose) => pose.ramp.deep),
    mid: mixColor((pose) => pose.ramp.mid),
    light: mixColor((pose) => pose.ramp.light),
    core: mixColor((pose) => pose.ramp.core),
  }
  result.eyeOuter = mixColor((pose) => pose.eyeOuter)
  result.eyeInner = mixColor((pose) => pose.eyeInner)
  return result
}

/**
 * Obtiene la emoción más fuerte de una mezcla.
 *
 * @param blend - Emociones sentidas.
 * @returns La emoción dominante, o `neutral` si no hay ninguna.
 */
export function dominantEmotion(blend: EmotionBlend): Emotion {
  let strongest: EmotionComponent = { name: 'neutral', intensity: 0 }
  for (const item of blend) {
    if (item.intensity > strongest.intensity) strongest = item
  }
  return strongest.name
}

/**
 * Elige una emoción al azar con probabilidad proporcional a su peso.
 *
 * @param blend - Emociones sentidas.
 * @returns La emoción elegida; puede ser la calma.
 */
export function sampleEmotion(blend: EmotionBlend): Emotion {
  let remaining = Math.random()
  const weights = blendWeights(blend)
  for (const item of weights) {
    remaining -= item.intensity
    if (remaining <= 0) return item.name
  }
  return 'neutral'
}

/**
 * Redacta la mezcla para mostrarla en pantalla, por ejemplo "Triste y preocupada".
 *
 * @param blend - Emociones sentidas.
 * @returns El texto, o una cadena vacía si Nova está en calma.
 */
export function describeBlend(blend: EmotionBlend): string {
  // Se muestran solo las emociones que se notan, de la más fuerte a la más débil.
  const labels = [...blend]
    .filter((item) => item.intensity >= MIN_LABEL_INTENSITY)
    .sort((a, b) => b.intensity - a.intensity)
    .slice(0, MAX_LABELS)
    .map((item) => EMOTION_LABELS[item.name].toLowerCase())
  if (labels.length === 0) return ''

  // Une los nombres con comas y una "y" final, con la primera letra en mayúscula.
  const text =
    labels.length === 1 ? labels[0] : `${labels.slice(0, -1).join(', ')} y ${labels[labels.length - 1]}`
  return text[0].toUpperCase() + text.slice(1)
}
