/** La ventana flotante: la crea, la muestra encima de todo y la mantiene en tu escritorio. */

const { BrowserWindow, screen, shell } = require('electron')
const fs = require('node:fs')
const path = require('node:path')
const { keepOnDisplay, savedPosition } = require('./position.cjs')
const { setTravelLoop } = require('./travel.cjs')
const { ROOT, SERVER_URL, WIDGET_LEVEL, WIDGET_SIZE } = require('./config.cjs')
const { state } = require('./state.cjs')

/** Crea la ventana flotante en la esquina inferior derecha. */
function createWidget() {
  const { workArea } = screen.getPrimaryDisplay()
  const position = savedPosition() ?? {
    x: workArea.x + workArea.width - WIDGET_SIZE.width - 16,
    y: workArea.y + workArea.height - WIDGET_SIZE.height - 16,
  }
  state.widget = new BrowserWindow({
    ...WIDGET_SIZE,
    ...position,
    transparent: true,
    frame: false,
    resizable: false,
    hasShadow: false,
    // La interfaz decide cuándo se ve; al aparecer no le quita el foco a lo que estés usando.
    show: false,
    alwaysOnTop: true,
    fullscreenable: false,
    backgroundColor: '#00000000',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      sandbox: true,
      // Oculta sigue atenta a la conexión y a su voz, sin que el sistema la frene.
      backgroundThrottling: false,
    },
  })
  state.widget.once('ready-to-show', () => {
    state.widget?.showInactive()
    setTravelLoop(true)
  })
  state.widget.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
  state.widget.setAlwaysOnTop(true, WIDGET_LEVEL)

  // Solo sus propias páginas se abren aquí; cualquier otro enlace va al navegador.
  state.widget.webContents.setWindowOpenHandler(({ url }) => {
    if (url === `${SERVER_URL}/`) {
      return { action: 'allow', overrideBrowserWindowOptions: { width: 900, height: 800, title: 'Nova' } }
    }
    if (url.startsWith('https://')) void shell.openExternal(url)
    return { action: 'deny' }
  })
  state.widget.on('closed', () => {
    state.widget = null
    setTravelLoop(false)
  })
  void state.widget.loadURL(`${SERVER_URL}/?widget=1`)
}

/**
 * Anota en un archivo cómo quedó la ventana: macOS no avisa cuando la deja fuera de la vista.
 *
 * @param {string} moment - Cuándo se anota.
 */
function logWindowState(moment) {
  const [x, y] = state.widget.getPosition()
  const line = `${new Date().toISOString()} ${moment} visible=${state.widget.isVisible()} todos_los_escritorios=${state.widget.isVisibleOnAllWorkspaces()} x=${x} y=${y}\n`
  fs.appendFile(path.join(ROOT, 'data', 'desktop-window.log'), line, { mode: 0o600 }, () => {})
}

/** Muestra la ventana sin quitar el foco, en el escritorio donde estés, y encima de las demás. */
function presentWidget() {
  keepOnDisplay()
  // macOS puede amarrarla a un escritorio: entonces se movía, pero no se veía en el tuyo.
  if (!state.widget.isVisibleOnAllWorkspaces()) {
    logWindowState('estaba amarrada a un escritorio')
    joinAllSpaces()
  }
  state.widget.setAlwaysOnTop(true, WIDGET_LEVEL)
  state.widget.showInactive()
  state.widget.moveTop()
  logWindowState('aparece')
}

/**
 * Vuelve a pedir que se vea en todos los escritorios, también sobre apps en pantalla completa.
 *
 * No se hace cada vez que aparece: pedirlo sin cambiar el tipo de proceso la dejaba fuera de las
 * apps en pantalla completa, y la app creía que se veía cuando no.
 */
function joinAllSpaces() {
  state.widget.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
}

module.exports = { createWidget, presentWidget, joinAllSpaces }
