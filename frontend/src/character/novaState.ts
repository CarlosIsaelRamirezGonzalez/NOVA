/**
 * Simulación de Nova: decide en cada paso cómo se mueve, sin dibujar nada.
 *
 * Cada parte vive en `character/state/`; aquí se reúne lo que usan el dibujo y el componente.
 */

export { CANVAS_SIZE, HEAD_Y, MAX_YAW } from './state/constants'
export { createNovaState } from './state/create'
export { flinch, poke, showBack, soothe, startDance, startSpin, startWave } from './state/gestures'
export { stepNova } from './state/step'
export type { NovaInput, NovaState, Particle } from './state/types'
