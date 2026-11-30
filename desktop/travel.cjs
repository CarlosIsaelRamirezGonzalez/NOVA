/** El paseo de Nova por la pantalla: a dónde va, cómo arranca y frena, y cuándo descansa. */

const { screen } = require('electron')
const { savePosition } = require('./position.cjs')
const { WIDGET_SIZE, TRAVEL_TICK_MS, WANDER_SPEED, WANDER_MIN_DISTANCE, WANDER_REST_MS, WANDER_LOOK_AHEAD_MS, SPEED_UP_MS, ARRIVAL_SPIN_CHANCE, ARRIVAL_EASE_PX, CURSOR_ACTIVE_MS } = require('./config.cjs')
const { state } = require('./state.cjs')

/**
 * Devuelve el área útil de la pantalla donde está Nova, y sus límites para que se vea completa.
 *
 * @returns {{left: number, top: number, right: number, bottom: number}} Los límites de la ventana.
 */
function travelArea() {
  const [x, y] = state.widget.getPosition()
  const center = { x: x + WIDGET_SIZE.width / 2, y: y + WIDGET_SIZE.height / 2 }
  const { workArea } = screen.getDisplayNearestPoint(center)
  return {
    left: workArea.x,
    top: workArea.y,
    right: workArea.x + workArea.width - WIDGET_SIZE.width,
    bottom: workArea.y + workArea.height - WIDGET_SIZE.height,
  }
}

/**
 * Comprueba si estás usando el mouse encima de la ventana: ahí no pasea, para que puedas tocarla.
 *
 * @returns {boolean} Si el cursor está encima y se movió hace poco.
 */
function cursorIsBusyOverWidget() {
  const cursor = screen.getCursorScreenPoint()
  if (cursor.x !== state.lastCursor.x || cursor.y !== state.lastCursor.y) {
    state.lastCursor = cursor
    state.lastCursorMoveAt = Date.now()
  }
  if (Date.now() - state.lastCursorMoveAt > CURSOR_ACTIVE_MS) return false
  const [x, y] = state.widget.getPosition()
  return cursor.x >= x && cursor.x < x + WIDGET_SIZE.width && cursor.y >= y && cursor.y < y + WIDGET_SIZE.height
}

/**
 * Elige un punto al azar de la pantalla, no demasiado cerca de donde está.
 *
 * @returns {{x: number, y: number, speed: number, isWander: boolean}} El siguiente viaje.
 */
function pickWanderTarget() {
  const area = travelArea()
  const [x, y] = state.widget.getPosition()
  // Un punto cualquiera dentro del área.
  const pick = () => ({
    x: area.left + Math.random() * (area.right - area.left),
    y: area.top + Math.random() * (area.bottom - area.top),
  })
  let target = pick()
  for (let attempt = 0; attempt < 8 && Math.hypot(target.x - x, target.y - y) < WANDER_MIN_DISTANCE; attempt += 1) {
    target = pick()
  }
  return { ...target, speed: WANDER_SPEED, isWander: true, startsAt: Date.now() + WANDER_LOOK_AHEAD_MS }
}

/**
 * Avisa a la interfaz cómo se mueve la ventana, para animar el cuerpo y la mirada.
 *
 * @param {number} vx - Velocidad horizontal, en píxeles por segundo.
 * @param {number} vy - Velocidad vertical, en píxeles por segundo.
 * @param {number} headingX - Parte horizontal de la dirección a la que va, de -1 a 1.
 * @param {number} headingY - Parte vertical de esa dirección; ambas en cero si no va a ningún lado.
 */
function sendTravel(vx, vy, headingX, headingY) {
  // Al salir, la ventana ya está destruida y escribirle lanza un error.
  if (!state.widget || state.widget.isDestroyed()) return
  state.widget.webContents.send('window-travel', vx, vy, headingX, headingY)
}

/** Avanza un paso del viaje actual, o decide el siguiente paseo. */
function stepTravel() {
  if (!state.widget || !state.widget.isVisible() || state.dragStart) return

  // Un paseo espera si la estás tocando; lo que le pediste, no.
  const isBlocked = cursorIsBusyOverWidget() && (!state.travel || state.travel.isWander)
  const isPaused = state.wanderPauses.size > 0 && state.travel?.isWander !== false
  if (isBlocked || isPaused) {
    if (isPaused) state.travel = null
    sendTravel(0, 0, 0, 0)
    return
  }
  if (!state.travel) {
    if (state.wanderEnabled && Date.now() >= state.nextWanderAt) state.travel = pickWanderTarget()
    return
  }

  const [x, y] = state.widget.getPosition()
  const distance = Math.hypot(state.travel.x - x, state.travel.y - y)
  const headingX = (state.travel.x - x) / Math.max(distance, 1)
  const headingY = (state.travel.y - y) / Math.max(distance, 1)
  const elapsed = Date.now() - state.travel.startsAt

  // Todavía no arranca: solo voltea a ver hacia allá.
  if (elapsed < 0) {
    sendTravel(0, 0, headingX, headingY)
    return
  }
  if (distance < 2) {
    state.widget.setPosition(Math.round(state.travel.x), Math.round(state.travel.y))
    sendTravel(0, 0, 0, 0)
    savePosition()
    if (state.travel.isWander) {
      // A veces, de puro gusto, da una vuelta al llegar.
      if (Math.random() < ARRIVAL_SPIN_CHANCE) state.widget.webContents.send('nova-pose', 'spin')
      state.nextWanderAt = Date.now() + WANDER_REST_MS.min + Math.random() * (WANDER_REST_MS.max - WANDER_REST_MS.min)
    }
    state.travel = null
    return
  }
  const speedUp = Math.min(1, 0.15 + elapsed / SPEED_UP_MS)
  const speed = Math.max(40, state.travel.speed * speedUp * Math.min(1, distance / ARRIVAL_EASE_PX))
  const step = Math.max(2, Math.min(distance, (speed * TRAVEL_TICK_MS) / 1000))
  state.widget.setPosition(Math.round(x + headingX * step), Math.round(y + headingY * step))
  sendTravel(headingX * speed, headingY * speed, headingX, headingY)
}

/**
 * Enciende o apaga el movimiento: oculta no tiene por qué seguir calculando.
 *
 * @param {boolean} isVisible - Si la ventana se ve.
 */
function setTravelLoop(isVisible) {
  if (state.travelTimer) clearInterval(state.travelTimer)
  state.travelTimer = isVisible ? setInterval(stepTravel, TRAVEL_TICK_MS) : null
  if (!isVisible) {
    state.travel = null
    sendTravel(0, 0, 0, 0)
  }
}

/** Si el cursor está en otra pantalla, aparece en esa, que es donde la estás ocupando. */
function moveToCursorDisplay() {
  const cursorDisplay = screen.getDisplayNearestPoint(screen.getCursorScreenPoint())
  const [x, y] = state.widget.getPosition()
  const center = { x: x + WIDGET_SIZE.width / 2, y: y + WIDGET_SIZE.height / 2 }
  if (screen.getDisplayNearestPoint(center).id === cursorDisplay.id) return
  const { workArea } = cursorDisplay
  state.widget.setPosition(
    Math.round(workArea.x + Math.random() * (workArea.width - WIDGET_SIZE.width)),
    Math.round(workArea.y + Math.random() * (workArea.height - WIDGET_SIZE.height)),
  )
}

module.exports = { travelArea, sendTravel, setTravelLoop, moveToCursorDisplay }
