/**
 * App de escritorio de Nova: ventana flotante, icono en la barra de menú y servidor local.
 *
 * Aquí se arranca la app y se atienden los mensajes de la interfaz. Lo demás vive en su módulo:
 * `server` (el servidor local), `widget` (la ventana), `position` (dónde está), `travel` (su paseo),
 * `commands` (las órdenes de voz), `tray` (la barra de menú), `config` y `state`.
 */

const { app, ipcMain, powerMonitor, screen, systemPreferences } = require('electron')
const { ATTENTION_REST_MS, COMMAND_REST_MS } = require('./config.cjs')
const { handleMoveCommand } = require('./commands.cjs')
const { clampToDisplay, savePosition } = require('./position.cjs')
const { startServer } = require('./server.cjs')
const { runSmokeTest } = require('./smokeTest.cjs')
const { state } = require('./state.cjs')
const { moveToCursorDisplay, setTravelLoop } = require('./travel.cjs')
const { buildTrayMenu, createTray } = require('./tray.cjs')
const { createWidget, joinAllSpaces, presentWidget } = require('./widget.cjs')

// Nova empieza a hablar sola cuando la llamas: no hay clic que autorice el audio.
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required')

// Solo una Nova a la vez: abrirla otra vez muestra la que ya existe.
if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => state.widget?.webContents.send('presence-command', 'summon'))

  // Arrastrar: la ventana sigue al cursor, y al soltarla recuerda dónde quedó.
  ipcMain.on('drag-start', (_event, screenX, screenY) => {
    if (!state.widget) return
    const [x, y] = state.widget.getPosition()
    state.dragStart = { x, y, screenX, screenY }
    state.travel = null
  })
  ipcMain.on('drag-move', (_event, screenX, screenY) => {
    if (!state.widget || !state.dragStart) return
    const next = clampToDisplay(
      state.dragStart.x + screenX - state.dragStart.screenX,
      state.dragStart.y + screenY - state.dragStart.screenY,
      screenX,
      screenY,
    )
    state.widget.setPosition(Math.round(next.x), Math.round(next.y))
  })
  ipcMain.on('drag-end', () => {
    state.dragStart = null
    // Si la dejaste en un lugar, no se va de inmediato.
    state.nextWanderAt = Date.now() + COMMAND_REST_MS
    savePosition()
  })

  // La interfaz avisa cuándo debe verse Nova; responde al terminar para animar su entrada.
  ipcMain.handle('set-present', (_event, present) => {
    if (!state.widget) return
    if (present && !state.widget.isVisible()) {
      moveToCursorDisplay()
      state.nextWanderAt = Math.max(state.nextWanderAt, Date.now() + ATTENTION_REST_MS)
    }
    if (present) presentWidget()
    else state.widget.hide()
    if (!present) savePosition()
    setTravelLoop(present)
  })

  ipcMain.on('move-to', (_event, place) => handleMoveCommand(place))
  ipcMain.on('microphone-state', (_event, enabled) => state.tray?.setContextMenu(buildTrayMenu(enabled)))
  ipcMain.on('pause-wander', (_event, reason, paused) => {
    if (paused) state.wanderPauses.add(reason)
    else {
      state.wanderPauses.delete(reason)
      state.nextWanderAt = Math.max(state.nextWanderAt, Date.now() + ATTENTION_REST_MS)
    }
  })

  // El permiso del micrófono se pide hasta que enciendes el micrófono.
  ipcMain.handle('request-microphone', () => systemPreferences.askForMediaAccess('microphone'))
  // El de la cámara, hasta la primera vez que le pides a Nova que mire.
  ipcMain.handle('request-camera', () => systemPreferences.askForMediaAccess('camera'))

  app.whenReady().then(async () => {
    app.dock?.hide()
    try {
      await startServer()
    } catch (error) {
      console.error(error)
      app.quit()
      return
    }
    createTray()
    createWidget()

    // Al despertar la Mac o cambiar de monitor, si debe verse, se vuelve a colocar.
    const refreshWidget = () => {
      if (!state.widget) return
      joinAllSpaces()
      if (state.widget.isVisible()) presentWidget()
    }
    powerMonitor.on('resume', refreshWidget)
    powerMonitor.on('unlock-screen', refreshWidget)
    screen.on('display-removed', refreshWidget)
    screen.on('display-metrics-changed', refreshWidget)

    // Prueba automática: guarda una captura de la ventana y cierra.
    const shot = process.env.NOVA_SMOKE_SHOT
    if (shot) void runSmokeTest(shot)
  })

  // Cerrar la ventana no apaga a Nova: sigue en la barra de menú.
  app.on('window-all-closed', () => {})

  // Apaga solo el servidor que esta app arrancó; así alcanza a subir los últimos cambios.
  app.on('before-quit', () => state.server?.kill('SIGTERM'))
}
