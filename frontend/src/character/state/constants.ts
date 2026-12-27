/** Medidas y tiempos de la animación de Nova: el lienzo, el giro, el mareo, el saludo y el baile. */

import { hex } from '@/character/pixelBuffer'

/** Lado del lienzo en píxeles reales. */
export const CANVAS_SIZE = 160
/** Fila en la que flota el centro de la cabeza. */
export const HEAD_Y = 74
/** Cuánto gira hacia un lado, en radianes: de frente es 0, y aquí ya se ve casi de perfil. */
export const MAX_YAW = 1.1
export const APPEAR_SECONDS = 1.5
export const MAX_PARTICLES = 90
export const WANDER_AFTER_SECONDS = 4
export const SPIN_SECONDS = 1.15
// Se marea si la sacuden: cada cambio brusco de dirección suma, y lo acumulado se va bajando.
export const SHAKE_MIN_SPEED = 220
export const SHAKE_REVERSALS_TO_DIZZY = 5
export const SHAKE_DECAY_PER_SECOND = 1
export const DIZZY_SECONDS = 4.5
// El saludo: alza una mano y la mueve de lado a lado.
export const WAVE_SECONDS = 2.4
// Lo bastante baja para que la mano salga al lado del casco, en vez de quedar detrás.
export const WAVE_ARM = 1.8
// A partir de este rumbo se ve de espaldas: unos 30 grados alrededor de ir recto hacia arriba.
export const BACK_VIEW_ANGLE = 2.6
// Baila si la alegría o la sorpresa llegan a este nivel de golpe; una buena noticia común no basta.
export const DANCE_THRESHOLD = 0.7
export const DANCE_JUMP = 0.05
export const DANCE_SECONDS = 3.8
export const DANCE_BEAT = 6.5
export const DANCE_SPIN_AT = 1.5
export const NOTE_COLORS = [hex('#FFE98A'), hex('#6FD3FF'), hex('#F2A7E8')]
// Cuánto se queda de espaldas si le pides que se voltee.
export const SHOW_BACK_SECONDS = 4
// El cuerpo se atrasa este tanto respecto a la cabeza mientras da la vuelta.
export const SPIN_BODY_LAG = 0.5
