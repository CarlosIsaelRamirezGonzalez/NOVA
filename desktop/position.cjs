/** Dónde está Nova en la pantalla: la recuerda, la mantiene visible y la regresa si se sale. */

const { app, screen } = require('electron')
const fs = require('node:fs')
const path = require('node:path')
const { WIDGET_SIZE, OFFSCREEN_MARGIN } = require('./config.cjs')
const { state } = require('./state.cjs')

/**
 * Devuelve el archivo donde se recuerda en qué parte de la pantalla quedó Nova.
 *
 * @returns {string} La ruta del archivo.
 */
const positionFile = () => path.join(app.getPath('userData'), 'nova-position.json')

/**
 * Lee la última posición de Nova.
 *
 * @returns {{x: number, y: number} | null} La posición, si sigue dentro de alguna pantalla.
 */
function savedPosition() {
  try {
    const { x, y } = JSON.parse(fs.readFileSync(positionFile(), 'utf8'))
    const { bounds } = screen.getDisplayNearestPoint({ x, y })
    const isVisible =
      x + WIDGET_SIZE.width > bounds.x &&
      x < bounds.x + bounds.width &&
      y + WIDGET_SIZE.height > bounds.y &&
      y < bounds.y + bounds.height
    return isVisible ? { x, y } : null
  } catch {
    return null
  }
}

/**
 * Evita que Nova se salga por completo de la pantalla en la que está el cursor.
 *
 * @param {number} x - Columna deseada de la ventana.
 * @param {number} y - Fila deseada de la ventana.
 * @param {number} screenX - Columna del cursor.
 * @param {number} screenY - Fila del cursor.
 * @returns {{x: number, y: number}} La posición permitida.
 */
function clampToDisplay(x, y, screenX, screenY) {
  const { bounds } = screen.getDisplayNearestPoint({ x: screenX, y: screenY })
  // Deja el valor entre los dos extremos.
  const limit = (value, low, high) => Math.min(high, Math.max(low, value))
  return {
    x: limit(x, bounds.x - WIDGET_SIZE.width + OFFSCREEN_MARGIN, bounds.x + bounds.width - OFFSCREEN_MARGIN),
    y: limit(y, bounds.y - WIDGET_SIZE.height + OFFSCREEN_MARGIN, bounds.y + bounds.height - OFFSCREEN_MARGIN),
  }
}

/** Guarda dónde quedó Nova, para que aparezca ahí la próxima vez. */
function savePosition() {
  if (!state.widget) return
  const [x, y] = state.widget.getPosition()
  fs.writeFileSync(positionFile(), JSON.stringify({ x, y }))
}

/** Regresa a Nova a la pantalla si la suya ya no está, por ejemplo al desconectar un monitor. */
function keepOnDisplay() {
  const [x, y] = state.widget.getPosition()
  const center = { x: x + WIDGET_SIZE.width / 2, y: y + WIDGET_SIZE.height / 2 }
  const { workArea } = screen.getDisplayNearestPoint(center)
  // Deja el valor entre los dos extremos.
  const limit = (value, low, high) => Math.min(high, Math.max(low, value))
  state.widget.setPosition(
    Math.round(limit(x, workArea.x, workArea.x + workArea.width - WIDGET_SIZE.width)),
    Math.round(limit(y, workArea.y, workArea.y + workArea.height - WIDGET_SIZE.height)),
  )
}

module.exports = { positionFile, savedPosition, clampToDisplay, savePosition, keepOnDisplay }
