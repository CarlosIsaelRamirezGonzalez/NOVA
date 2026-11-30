/** Cómo se muestra lo que pasa: textos de estado, la actividad del personaje y el texto de Nova. */

import type { Activity, EmotionBlend } from '../character/emotions'
import type { ListenState } from '../connection/protocol'
import type { Phase, WebSearchStage } from '../connection/turn'

/** Si esta ventana es la flotante de la app de escritorio. */
export const IS_WIDGET = new URLSearchParams(location.search).has('widget')

/** Texto del botón del micrófono según lo que esté pasando. */
export const LISTEN_LABELS: Record<ListenState, string> = {
  off: 'Micrófono apagado',
  loading: 'Preparando…',
  waiting: 'Micrófono encendido',
  hearing: 'Te escucho…',
  conversing: 'Te escucho…',
  transcribing: 'Entendiendo…',
  error: 'Micrófono sin permiso',
}

/** Texto del estado según lo que está haciendo Nova. */
export const STATUS: Record<Activity, string> = {
  idle: 'En línea',
  listening: 'Escuchando',
  thinking: 'Pensando',
  speaking: 'Hablando',
  searching: 'Buscando en internet',
  reading: 'Contándote lo que encontró',
  writing: 'Escribiendo en tu app',
  browsing: 'Usando tu navegador',
}

/**
 * Quita las marcas de voz ([laugh], <whisper>…), que son para el TTS y no para leerlas.
 *
 * @param text - Respuesta de Nova, posiblemente aún incompleta.
 * @returns El texto listo para mostrarse.
 */
export const stripMarkup = (text: string) =>
  text
    .replace(/\[\/?[a-z-]+\]|<\/?[a-z-]+>/g, '')
    .replace(/[[<][a-z/-]*$/, '')
    .replace(/ {2,}/g, ' ')
    .trim()

/**
 * Combina lo que Nova siente con sus reacciones instintivas a la cámara.
 *
 * @param feeling - Emociones de la conversación.
 * @param reflex - Reacción a lo que detecta la cámara.
 * @returns La mezcla que muestra el personaje; de cada emoción gana la más intensa.
 */
export function combineBlends(feeling: EmotionBlend, reflex: EmotionBlend): EmotionBlend {
  const extra = reflex.filter((item) => !feeling.some((other) => other.name === item.name))
  return [
    ...feeling.map((item) => ({
      name: item.name,
      intensity: Math.max(
        item.intensity,
        reflex.find((other) => other.name === item.name)?.intensity ?? 0,
      ),
    })),
    ...extra,
  ]
}

/** Lo que se sabe para decidir qué está haciendo el personaje. */
type ActivityInput = {
  webSearch: WebSearchStage
  listenState: ListenState
  phase: Phase
  dictating: boolean
  draft: string
}

/**
 * La actividad del personaje combina la fase del turno con lo que hace el usuario.
 *
 * @param input - Herramienta en uso, micrófono, fase del turno, dictado y lo escrito.
 * @returns Lo que muestra el personaje.
 */
export function chooseActivity({ webSearch, listenState, phase, dictating, draft }: ActivityInput): Activity {
  if (webSearch !== 'none') return webSearch
  if (listenState === 'transcribing') return 'thinking'
  if (listenState === 'hearing' || listenState === 'conversing') return 'listening'
  if (phase !== 'idle') return phase
  return dictating || draft ? 'listening' : 'idle'
}
