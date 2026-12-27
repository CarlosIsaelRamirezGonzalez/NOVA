/**
 * Simulación de Nova: decide en cada paso cómo se mueve, sin dibujar nada.
 *
 * Cada parte vive en `character/state/`; aquí se reúne lo que usan el dibujo y el componente.
 */

export { CANVAS_SIZE, HEAD_Y, MAX_YAW } from '@/character/state/constants'
export { createNovaState } from '@/character/state/create'
export { flinch, poke, showBack, soothe, startDance, startSpin, startWave } from '@/character/state/gestures'
export { stepNova } from '@/character/state/step'
export type { NovaInput, NovaState, Particle } from '@/character/state/types'
