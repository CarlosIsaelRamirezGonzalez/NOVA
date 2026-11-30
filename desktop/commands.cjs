/** Lo que le pides a Nova con la voz sobre dónde ponerse: moverse, quedarse, pasear o esconderse. */

const { sendTravel, travelArea } = require('./travel.cjs')
const { COMMAND_SPEED, COMMAND_REST_MS, COMMAND_LOOK_AHEAD_MS } = require('./config.cjs')
const { state } = require('./state.cjs')

/**
 * Calcula a dónde ir según lo que le pediste.
 *
 * @param {string} place - Lugar pedido, como `away`, `left` o `top_right`.
 * @returns {{x: number, y: number} | null} El destino, o `null` si no es un lugar.
 */
function commandTarget(place) {
  const area = travelArea()
  const [x, y] = state.widget.getPosition()
  const stepX = (area.right - area.left) * 0.4
  const stepY = (area.bottom - area.top) * 0.4
  // Mantiene la columna dentro del área.
  const limitX = (value) => Math.min(area.right, Math.max(area.left, value))
  // Mantiene la fila dentro del área.
  const limitY = (value) => Math.min(area.bottom, Math.max(area.top, value))
  const corners = [
    { x: area.left, y: area.top },
    { x: area.right, y: area.top },
    { x: area.left, y: area.bottom },
    { x: area.right, y: area.bottom },
  ]
  switch (place) {
    case 'away':
      // Se va a la esquina más lejana: lo que te tapaba está donde ella estaba.
      return corners.reduce((best, corner) =>
        Math.hypot(corner.x - x, corner.y - y) > Math.hypot(best.x - x, best.y - y) ? corner : best,
      )
    case 'left':
      return { x: limitX(x - stepX), y }
    case 'right':
      return { x: limitX(x + stepX), y }
    case 'up':
      return { x, y: limitY(y - stepY) }
    case 'down':
      return { x, y: limitY(y + stepY) }
    case 'top_left':
      return corners[0]
    case 'top_right':
      return corners[1]
    case 'bottom_left':
      return corners[2]
    case 'bottom_right':
      return corners[3]
    case 'center':
      return { x: (area.left + area.right) / 2, y: (area.top + area.bottom) / 2 }
    default:
      return null
  }
}

/**
 * Obedece lo que le pediste con la voz.
 *
 * @param {string} place - Lugar pedido, `stay`, `roam` o `hide`.
 */
function handleMoveCommand(place) {
  if (!state.widget) return
  if (place === 'hide') {
    state.widget.webContents.send('presence-command', 'dismiss')
    return
  }
  if (place === 'spin' || place === 'show_back' || place === 'dance') {
    state.widget.webContents.send('nova-pose', place)
    return
  }
  if (place === 'stay') {
    state.wanderEnabled = false
    state.travel = null
    sendTravel(0, 0, 0, 0)
    return
  }
  if (place === 'roam') {
    state.wanderEnabled = true
    state.nextWanderAt = 0
    return
  }
  const target = commandTarget(place)
  if (!target) return
  state.travel = { ...target, speed: COMMAND_SPEED, isWander: false, startsAt: Date.now() + COMMAND_LOOK_AHEAD_MS }
  state.nextWanderAt = Date.now() + COMMAND_REST_MS
}

module.exports = { handleMoveCommand }
