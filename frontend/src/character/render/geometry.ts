/** Las medidas de Nova y cómo se calcula su cabeza redonda al girar. */

import { MAX_YAW } from '@/character/novaState'

// La cabeza y el cuerpo se dibujan como si fueran redondos: al girar, todo se recorre sobre ellos.
export const HEAD_RADIUS = 25
export const BODY_RADIUS = 14
// Medidas tomadas de la hoja del personaje.
export const HELMET_RX = 24.5
export const HELMET_RY = 20.5
export const VISOR_RY = 14.4
export const ARM_REACH = 22
// De perfil, el visor ocupa más del casco, como en la hoja de referencia del personaje.
export const VISOR_ANGLE = 0.95
export const VISOR_PROFILE_ANGLE = 0.4
// Los ojos y la gema giran menos que el casco: si no, se pegan a la orilla y la cara se pierde.
export const FACE_TURN = 0.7
// La gema gira más que la cara: de perfil ya no se ve.
export const GEM_TURN = 1.2
// Si el visor se ve más angosto que esto, ya quedó del otro lado de la cabeza.
export const MIN_VISOR_HALF = 2.5
// Hojas de fuego que cubren toda la nuca: nacen del cuello y suben por encima del casco.
export const NAPE_PETALS = [
  { angle: -1.5, length: 34, width: 8, seed: 1 },
  { angle: 1.52, length: 33, width: 8, seed: 2 },
  { angle: -1.14, length: 38, width: 12, seed: 3 },
  { angle: 1.16, length: 37, width: 12, seed: 4 },
  { angle: -0.74, length: 44, width: 13, seed: 5 },
  { angle: 0.76, length: 43, width: 13, seed: 6 },
  { angle: -0.34, length: 48, width: 13, seed: 7 },
  { angle: 0.36, length: 47, width: 13, seed: 8 },
  { angle: 0.02, length: 52, width: 12, seed: 9 },
]
export const NAPE_BASE_Y = 16
// Hasta que la nuca queda bastante de frente, el casco aún se ve y las llamas siguen detrás.
export const NAPE_STARTS_AT = 0.6
export const NAPE_FULL_AT = 0.9
export const EYE_ANGLE = 0.43
export const SHOULDER_ANGLE = 1.1
// Por debajo de este ancho aparente, una parte ya quedó del otro lado y no se dibuja.
export const MIN_VISIBLE = 0.45

/**
 * Calcula dónde se ve un punto de una superficie redonda que está girando.
 *
 * @param radius - Radio de la superficie.
 * @param angle - Ángulo del punto ya sumado el giro; 0 es de frente.
 * @returns Su distancia al centro y qué tan de frente se ve, de -1 a 1; negativo es atrás.
 */
export const onRound = (radius: number, angle: number) => ({
  x: radius * Math.sin(angle),
  facing: Math.cos(angle),
})

/**
 * Lleva un giro al rango de -PI a PI, sin importar cuántas vueltas haya dado.
 *
 * @param yaw - Giro en radianes.
 * @returns El mismo giro, dentro del rango.
 */
export const wrapYaw = (yaw: number) => Math.atan2(Math.sin(yaw), Math.cos(yaw))

/**
 * Dice qué tan de perfil está un giro; de frente y de espaldas es 0.
 *
 * @param yaw - Giro en radianes.
 * @returns De 0 a 1.
 */
export const profileAmount = (yaw: number) => Math.min(1, Math.abs(Math.sin(yaw)) / Math.sin(MAX_YAW))
