/** Lo que siente Nova en la interfaz: llega del servidor y se desvanece poco a poco. */

import { useCallback, useEffect, useState } from 'react'
import { EMOTIONS, type EmotionBlend, type EmotionComponent } from '@/character/emotions'

// Igual que en el backend: lo que siente pierde la mitad de su fuerza cada minuto.
const EMOTION_HALF_LIFE_MS = 60000
const EMOTION_FADE_STEP_MS = 1000
const MIN_EMOTION_INTENSITY = 0.08

/**
 * Guarda la mezcla de emociones y la va apagando con el tiempo, en vez de quitarla de golpe.
 *
 * @returns La mezcla actual, cómo reemplazarla con lo que manda el servidor y cómo borrarla.
 */
export function useEmotionBlend() {
  const [blend, setBlend] = useState<EmotionBlend>([])

  useEffect(() => {
    const factor = 0.5 ** (EMOTION_FADE_STEP_MS / EMOTION_HALF_LIFE_MS)
    const timer = setInterval(() => {
      setBlend((current) =>
        current.length === 0
          ? current
          : current
              .map((item) => ({ ...item, intensity: item.intensity * factor }))
              .filter((item) => item.intensity >= MIN_EMOTION_INTENSITY),
      )
    }, EMOTION_FADE_STEP_MS)
    return () => clearInterval(timer)
  }, [])

  // Descarta emociones que esta versión de la interfaz no conozca.
  const receive = useCallback((components: { name: string; intensity: number }[]) => {
    setBlend(
      components.filter((item): item is EmotionComponent => (EMOTIONS as readonly string[]).includes(item.name)),
    )
  }, [])

  const clear = useCallback(() => setBlend([]), [])

  return { blend, receive, clear }
}
