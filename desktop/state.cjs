/** Lo que cambia mientras la app corre: la ventana, el icono, el servidor y el paseo de Nova. */

/** Estado compartido por los módulos de la app; cada uno lee y cambia lo que le toca. */
const state = {
  server: null,
  widget: null,
  tray: null,
  dragStart: null,
  // A dónde va ahora, si anda de paseo o si se lo pediste, y si tiene permiso de pasear.
  travel: null,
  travelTimer: null,
  wanderEnabled: true,
  nextWanderAt: 0,
  // Por qué no debe pasear ahora, como la compu abierta o estar bailando.
  wanderPauses: new Set(),
  lastCursor: { x: 0, y: 0 },
  lastCursorMoveAt: 0,
}

module.exports = { state }
