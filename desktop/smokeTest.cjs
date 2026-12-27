/** Prueba automática de la app: arrastra a Nova, guarda capturas y cierra. */

const { app } = require('electron')
const fs = require('node:fs')
const { positionFile } = require('./position.cjs')
const { state } = require('./state.cjs')

/**
 * Prueba automática: simula arrastrar a Nova, guarda capturas y cierra la app.
 *
 * @param {string} shot - Archivo de la captura; las demás agregan un sufijo.
 */
async function runSmokeTest(shot) {
  // Espera el tiempo indicado.
  const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))
  // Guarda una captura de la ventana con un sufijo en el nombre.
  const capture = async (suffix) =>
    fs.writeFileSync(shot.replace('.png', `${suffix}.png`), (await state.widget.webContents.capturePage()).toPNG())
  // Simula un evento del mouse sobre Nova.
  const mouse = (type, x, y) =>
    state.widget.webContents.sendInputEvent({ type, x: 150, y: 170, globalX: x, globalY: y, button: 'left', clickCount: 1 })

  await wait(7000)
  await capture('')
  const [startX, startY] = state.widget.getPosition()
  console.log('posición inicial', startX, startY)

  // Toma a Nova y la lleva hacia arriba a la izquierda, en pasos.
  mouse('mouseDown', startX + 150, startY + 170)
  for (let step = 1; step <= 30; step += 1) {
    mouse('mouseMove', startX + 150 - step * 12, startY + 170 - step * 6)
    await wait(30)
  }
  await capture('-agarrada')
  console.log('posición arrastrando', ...state.widget.getPosition())
  mouse('mouseUp', startX + 150 - 360, startY + 170 - 180)
  await wait(120)
  await capture('-soltando')
  await wait(1500)
  await capture('-final')
  console.log('posición final', ...state.widget.getPosition(), 'guardada', fs.existsSync(positionFile()))
  app.quit()
}

module.exports = { runSmokeTest }
