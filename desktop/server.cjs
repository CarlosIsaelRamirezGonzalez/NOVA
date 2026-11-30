/** El servidor local de Nova: lo arranca si no está corriendo y espera a que responda. */

const { spawn, spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')
const { ROOT, SERVER_URL, SERVER_START_TIMEOUT_MS } = require('./config.cjs')
const { state } = require('./state.cjs')

/**
 * Comprueba si el servidor ya responde.
 *
 * @returns {Promise<boolean>} Si está disponible.
 */
async function serverIsUp() {
  try {
    return (await fetch(SERVER_URL)).ok
  } catch {
    return false
  }
}

/** Compila la interfaz si todavía no existe, porque el servidor es quien la entrega. */
function buildFrontendIfMissing() {
  if (fs.existsSync(path.join(ROOT, 'frontend', 'dist', 'index.html'))) return
  spawnSync('npm', ['--prefix', 'frontend', 'run', 'build'], { cwd: ROOT, stdio: 'inherit' })
}

/** Arranca el servidor, salvo que ya esté corriendo, y espera a que responda. */
async function startServer() {
  if (await serverIsUp()) return
  buildFrontendIfMissing()

  // Lo que imprime el servidor queda en un archivo privado, para poder revisar errores.
  const logPath = path.join(ROOT, 'data', 'desktop.log')
  const log = fs.openSync(logPath, 'a', 0o600)
  state.server = spawn(path.join(ROOT, '.venv', 'bin', 'python'), ['server.py'], {
    cwd: ROOT,
    stdio: ['ignore', log, log],
  })

  const deadline = Date.now() + SERVER_START_TIMEOUT_MS
  while (Date.now() < deadline) {
    if (await serverIsUp()) return
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  throw new Error(`El servidor no arrancó; revisa ${logPath}`)
}

module.exports = { startServer }
