/** Valores fijos de la app de escritorio: dónde corre el servidor, el tamaño de Nova y cómo pasea. */

const os = require('node:os')
const path = require('node:path')

const ROOT = path.resolve(__dirname, '..')
const SERVER_URL = 'http://127.0.0.1:8787'
// Una presentación de Keynote a pantalla completa queda encima del nivel 'floating' y la tapaba.
const WIDGET_LEVEL = 'screen-saver'
const SERVER_START_TIMEOUT_MS = 90_000
const WIDGET_SIZE = { width: 300, height: 400 }
// Cuánto de la ventana puede salirse del borde: Nova nunca se pierde de vista.
const OFFSCREEN_MARGIN = 80
const TRAVEL_TICK_MS = 16
const WANDER_SPEED = 170
const COMMAND_SPEED = 1100
const WANDER_MIN_DISTANCE = 220
const WANDER_REST_MS = { min: 2500, max: 6000 }
// Al aparecer, o al terminar de atenderte, se queda un rato contigo antes de irse a pasear.
const ATTENTION_REST_MS = 8000
// Si le pides que se quite, no regresa paseando a tapar lo que estás viendo.
const COMMAND_REST_MS = 45_000
// Primero voltea a ver a dónde va y luego arranca poco a poco.
const WANDER_LOOK_AHEAD_MS = 550
const COMMAND_LOOK_AHEAD_MS = 160
const SPEED_UP_MS = 450
const ARRIVAL_SPIN_CHANCE = 0.15
// Frena al llegar, en vez de detenerse de golpe.
const ARRIVAL_EASE_PX = 140
// Solo se detiene si estás usando el mouse encima de ella: un cursor olvidado no la atrapa.
const CURSOR_ACTIVE_MS = 2000
const AUTOSTART_LABEL = 'com.nova.desktop'
const AUTOSTART_FILE = path.join(os.homedir(), 'Library', 'LaunchAgents', `${AUTOSTART_LABEL}.plist`)

module.exports = { ROOT, SERVER_URL, WIDGET_LEVEL, SERVER_START_TIMEOUT_MS, WIDGET_SIZE, OFFSCREEN_MARGIN, TRAVEL_TICK_MS, WANDER_SPEED, COMMAND_SPEED, WANDER_MIN_DISTANCE, WANDER_REST_MS, ATTENTION_REST_MS, COMMAND_REST_MS, WANDER_LOOK_AHEAD_MS, COMMAND_LOOK_AHEAD_MS, SPEED_UP_MS, ARRIVAL_SPIN_CHANCE, ARRIVAL_EASE_PX, CURSOR_ACTIVE_MS, AUTOSTART_LABEL, AUTOSTART_FILE }
