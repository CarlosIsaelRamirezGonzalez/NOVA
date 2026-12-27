/** Cálculos chicos que usa toda la simulación: acercarse a una meta, limitar, azar y giros. */

import { BACK_VIEW_ANGLE, MAX_YAW } from '@/character/state/constants'

/**
 * Acerca un valor a su objetivo de forma suave e independiente de los FPS.
 *
 * @param value - Valor actual.
 * @param target - Valor objetivo.
 * @param rate - Rapidez de la transición.
 * @param dt - Segundos transcurridos.
 * @returns El valor actualizado.
 */
export const approach = (value: number, target: number, rate: number, dt: number) =>
  value + (target - value) * (1 - Math.exp(-rate * dt))
/**
 * Limita un valor a un rango.
 *
 * @param value - Valor original.
 * @param low - Mínimo permitido.
 * @param high - Máximo permitido.
 * @returns El valor dentro del rango.
 */
export const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))
/**
 * Genera un número aleatorio en un rango.
 *
 * @param low - Mínimo.
 * @param high - Máximo.
 * @returns El número generado.
 */
export const random = (low: number, high: number) => low + Math.random() * (high - low)

/**
 * Calcula el camino más corto entre dos giros.
 *
 * @param from - Giro actual.
 * @param to - Giro deseado.
 * @returns Lo que hay que girar, de -PI a PI.
 */
export const shortestTurn = (from: number, to: number) => {
  const difference = to - from
  return Math.atan2(Math.sin(difference), Math.cos(difference))
}

/**
 * Convierte una dirección en un giro. Se queda en las vistas de la hoja del personaje: abajo se ve
 * de frente, de lado casi de perfil, y solo de espaldas si sube casi en línea recta.
 *
 * @param x - Parte horizontal de la dirección.
 * @param y - Parte vertical de la dirección; positiva hacia abajo.
 * @returns El giro en radianes.
 */
export function yawForHeading(x: number, y: number) {
  const angle = Math.atan2(Math.abs(x), y)
  const sideAngle = Math.PI / 2
  const yaw = angle <= sideAngle ? angle * (MAX_YAW / sideAngle) : angle > BACK_VIEW_ANGLE ? Math.PI : MAX_YAW
  return Math.sign(x || 1) * yaw
}
