/**
 * El icono de la barra de menú: mostrar u ocultar a Nova, el micrófono, abrir al iniciar sesión y
 * copiar el código que empareja la extensión de Chrome.
 */

const { app, clipboard, Menu, Tray, nativeImage } = require('electron')
const fs = require('node:fs')
const path = require('node:path')
const { createWidget } = require('./widget.cjs')
const { AUTOSTART_LABEL, AUTOSTART_FILE, ROOT } = require('./config.cjs')
const { state } = require('./state.cjs')

/**
 * Enciende o apaga el arranque de Nova al iniciar sesión, con un agente de tu usuario.
 *
 * @param {boolean} enabled - Si debe abrirse al iniciar sesión.
 */
function setAutostart(enabled) {
  if (!enabled) {
    fs.rmSync(AUTOSTART_FILE, { force: true })
    return
  }
  const plist = `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>${AUTOSTART_LABEL}</string>
  <key>ProgramArguments</key><array><string>${process.execPath}</string><string>${__dirname}</string></array>
  <key>RunAtLoad</key><true/>
</dict></plist>
`
  fs.mkdirSync(path.dirname(AUTOSTART_FILE), { recursive: true })
  fs.writeFileSync(AUTOSTART_FILE, plist)
}

// Lo crea el servidor de Python al arrancar (`nova/server/bridge_pairing.py`).
const PAIRING_FILE = path.join(ROOT, 'data', 'browser_bridge_token')

/** Copia al portapapeles el código que empareja la extensión de Chrome con esta Mac. */
function copyPairingCode() {
  try {
    clipboard.writeText(fs.readFileSync(PAIRING_FILE, 'utf8').trim())
  } catch (error) {
    console.error('[Nova] Todavía no existe el código; arranca a Nova primero', error)
  }
}

/**
 * Arma el menú de la barra de menú.
 *
 * @param {boolean} isMicrophoneOn - Si el micrófono está encendido.
 * @returns {Menu} El menú.
 */
function buildTrayMenu(isMicrophoneOn) {
  return Menu.buildFromTemplate([
    {
      label: 'Mostrar u ocultar a Nova',
      click: () => {
        if (!state.widget) createWidget()
        else state.widget.webContents.send('presence-command', 'toggle')
      },
    },
    {
      label: 'Micrófono encendido',
      type: 'checkbox',
      checked: isMicrophoneOn,
      click: () => state.widget?.webContents.send('microphone-command'),
    },
    { type: 'separator' },
    { label: 'Copiar código para Chrome', click: copyPairingCode },
    {
      label: 'Abrir al iniciar sesión',
      type: 'checkbox',
      checked: fs.existsSync(AUTOSTART_FILE),
      click: (item) => setAutostart(item.checked),
    },
    { type: 'separator' },
    { label: 'Salir', click: () => app.quit() },
  ])
}

/** Crea el icono de la barra de menú con sus opciones. */
function createTray() {
  // La cabeza de Nova a color, recortada de la hoja del personaje. No es plantilla: macOS la
  // pintaría de un solo color. Electron toma solo `trayIcon@2x.png` en pantallas Retina.
  const icon = nativeImage.createFromPath(path.join(__dirname, 'trayIcon.png'))
  state.tray = new Tray(icon)
  state.tray.setToolTip('Nova')
  state.tray.setContextMenu(buildTrayMenu(true))
}

module.exports = { buildTrayMenu, createTray }
