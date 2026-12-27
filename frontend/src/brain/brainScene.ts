/**
 * Escena 3D del cerebro de Nova: cada recuerdo es una neurona y cada parecido, un axón.
 *
 * Está en capas dentro de `scene/`: la base (motor, cámara y tejido), la red (neuronas y axones)
 * y el movimiento (impulsos y brillo). Aquí queda lo que usa la interfaz.
 */

import * as THREE from 'three'
import type { BrainMemory, Recall } from '@/connection/protocol'
import { LABEL_CHARS, FEW_NEURONS, NIGHT_COLOR } from '@/brain/scene/shared'
import { SceneMotion } from '@/brain/scene/SceneMotion'

export { dominantEmotion, EMOTION_COLORS } from '@/brain/scene/shared'

/** Dibuja y anima las neuronas; la interfaz solo le pasa datos y le pregunta qué hay bajo el cursor. */
export class BrainScene extends SceneMotion {
  /**
   * Prepara la escena y empieza a dibujar.
   *
   * @param stage - Elemento donde se coloca el lienzo 3D.
   * @param labels - Lienzo transparente para los textos, encima del 3D.
   * @throws Error si el navegador no puede iniciar WebGL.
   */
  constructor(stage: HTMLElement, labels: HTMLCanvasElement) {
    super(stage, labels)
    this.frame = requestAnimationFrame(this.draw)
  }

  /**
   * Registra lo último que recordó Nova.
   *
   * @param recall - Recuerdos evocados y cuándo.
   */
  setRecall(recall: Recall | null): void {
    this.recall = recall
  }


  /**
   * Marca una neurona como elegida y lleva la cámara hacia ella.
   *
   * @param id - Identificador del recuerdo, o `null` para volver a la vista general.
   */
  setSelected(id: number | null): void {
    this.selectedId = id
  }


  /**
   * Marca la neurona bajo el cursor.
   *
   * @param id - Identificador del recuerdo, o `null` si no hay ninguno.
   */
  setHovered(id: number | null): void {
    this.hoveredId = id
  }


  /**
   * Busca qué recuerdo está bajo el cursor. Elige el más cercano en pantalla, con un
   * margen generoso, porque atinarle exacto a una neurona que gira sería frustrante.
   *
   * @param clientX - Columna del cursor en la ventana.
   * @param clientY - Fila del cursor en la ventana.
   * @returns El recuerdo encontrado, si hay alguno.
   */
  pick(clientX: number, clientY: number): BrainMemory | undefined {
    const rect = this.stage.getBoundingClientRect()
    let found: BrainMemory | undefined
    let bestDistance = Number.POSITIVE_INFINITY
    for (const neuron of this.neurons.values()) {
      const screen = this.toScreen(neuron)
      if (!screen) continue
      const distance = Math.hypot(screen.x - (clientX - rect.left), screen.y - (clientY - rect.top))
      if (distance <= Math.max(16, screen.radius + 8) && distance < bestDistance) {
        bestDistance = distance
        found = neuron.memory
      }
    }
    return found
  }


  /**
   * Dibuja los nombres de los recuerdos encima del 3D. Los lejanos se desvanecen, y los
   * que se encimarían con otro más importante no se dibujan, para que se puedan leer.
   *
   * @param glow - Qué tan encendido sigue el último recuerdo.
   */
  private drawLabels(glow: number): void {
    const context = this.labelContext
    if (!context) return
    const width = this.stage.clientWidth
    context.clearRect(0, 0, width, this.stage.clientHeight)
    context.font = '12px ui-sans-serif, system-ui, sans-serif'
    context.textAlign = 'center'
    context.shadowColor = NIGHT_COLOR
    context.shadowBlur = 5

    // Reúne las etiquetas: primero las importantes y después de cerca a lejos.
    const entries = [...this.neurons.values()]
      .filter((neuron) => neuron.group.visible)
      .flatMap((neuron) => {
        const screen = this.toScreen(neuron)
        if (!screen) return []
        const id = neuron.memory.id
        const priority =
          id === this.selectedId || id === this.hoveredId || (glow > 0 && this.recall?.ids.includes(id))
        return [{ neuron, screen, priority: Boolean(priority) }]
      })
      .sort((a, b) => Number(b.priority) - Number(a.priority) || a.screen.depth - b.screen.depth)

    // Coloca cada etiqueta si no choca con una ya colocada.
    const distance = this.camera.position.distanceTo(this.controls.target)
    const placed: { left: number; right: number; top: number; bottom: number }[] = []
    for (const { neuron, screen, priority } of entries) {
      const fade = 1 - THREE.MathUtils.clamp((screen.depth - distance + this.tissueRadius * 0.3) / this.tissueRadius, 0, 1)
      // Con pocos recuerdos caben todos los textos; con muchos solo se leen los cercanos.
      if (!priority && fade < 0.45 && this.neurons.size > FEW_NEURONS) continue

      const content = neuron.memory.content
      const text = content.length > LABEL_CHARS ? `${content.slice(0, LABEL_CHARS)}…` : content
      const half = context.measureText(text).width / 2
      const y = screen.y + screen.radius + 16
      const box = { left: screen.x - half - 4, right: screen.x + half + 4, top: y - 13, bottom: y + 4 }
      const collides = placed.some(
        (other) =>
          box.left < other.right && box.right > other.left && box.top < other.bottom && box.bottom > other.top,
      )
      if (collides) continue
      placed.push(box)

      context.globalAlpha = priority ? 1 : Math.max(this.neurons.size > FEW_NEURONS ? 0 : 0.6, 0.2 + fade * 0.7)
      context.fillStyle = priority ? '#f1f1ff' : '#aaaee0'
      context.fillText(text, screen.x, y)
    }
    context.globalAlpha = 1
  }


  /**
   * Dibuja un cuadro.
   *
   * @param timestamp - Momento actual, en el reloj de la animación.
   */
  private readonly draw = (timestamp: number) => {
    this.frame = requestAnimationFrame(this.draw)
    // Limita el salto de tiempo: al volver de otra pestaña no debe saltarse la animación.
    const delta = Math.min(0.05, (timestamp - this.lastFrame) / 1000)
    this.lastFrame = timestamp

    const glow = this.recallGlow(timestamp)
    this.fireSpikes(timestamp, glow)
    this.updateSpikes(Math.max(delta, 0))
    this.updateNeurons(timestamp, glow)
    this.updateCamera(Math.max(delta, 0))
    this.composer.render(Math.max(delta, 0))
    this.drawLabels(glow)
  }
}
