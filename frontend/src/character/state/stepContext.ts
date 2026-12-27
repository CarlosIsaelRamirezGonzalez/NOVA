/** Lo que las fases de un paso se pasan entre sí. */

import { performEmotions } from '@/character/state/pose'

/** Lo que una fase del paso le pasa a las siguientes. */
export type StepContext = {
  motion: number
  dizziness: number
  isDancing: boolean
  beat: number
  held: boolean
  searching: boolean
  reading: boolean
  speed: number
}

/** Lo que las emociones suman a la mirada y a cada brazo. */
export type Acting = ReturnType<typeof performEmotions>
