/** Lo que se mueve en la escena del cerebro en cada cuadro. */

import * as THREE from 'three'
import { RECALL_GLOW_MS, RECALL_SPIKE_MS, AMBIENT_SPIKE_MS, GROWTH_MS, ReversedCurve } from '@/brain/scene/shared'
import { SceneNetwork } from '@/brain/scene/SceneNetwork'

/** El movimiento de cada cuadro: los impulsos, el brillo de las neuronas y la cámara. */
export abstract class SceneMotion extends SceneNetwork {

  /**
   * Calcula qué tan encendido sigue lo último que recordó Nova.
   *
   * @param now - Momento actual.
   * @returns Un valor de 1 (recién evocado) a 0 (apagado).
   */
  protected recallGlow(now: number): number {
    return this.recall ? Math.max(0, 1 - (now - this.recall.at) / RECALL_GLOW_MS) : 0
  }


  /**
   * Lanza un impulso eléctrico, si queda lugar para otro.
   *
   * @param curve - Camino que recorre.
   * @param speed - Fracción del camino que avanza por segundo.
   * @param size - Radio del impulso.
   */
  protected fireSpike(curve: THREE.Curve<THREE.Vector3>, speed: number, size: number): void {
    const slot = this.spikes.indexOf(null)
    if (slot >= 0) this.spikes[slot] = { curve, progress: 0, speed, size }
  }


  /**
   * Hace disparar a las neuronas: las evocadas lanzan impulsos por sus axones, y de vez en
   * cuando hay uno espontáneo.
   *
   * @param now - Momento actual.
   * @param glow - Qué tan encendido sigue el último recuerdo.
   */
  protected fireSpikes(now: number, glow: number): void {
    if (this.reducedMotion) return

    // Impulsos del recuerdo: salen de la neurona evocada, invirtiendo la curva si hace falta.
    if (glow > 0 && now - this.lastRecallSpike > RECALL_SPIKE_MS) {
      this.lastRecallSpike = now
      for (const axon of this.axons.values()) {
        const fromSource = this.recall?.ids.includes(axon.source)
        const fromTarget = this.recall?.ids.includes(axon.target)
        if (fromSource) this.fireSpike(axon.curve, 1.1, 1.5)
        if (fromTarget) this.fireSpike(new ReversedCurve(axon.curve), 1.1, 1.5)
      }
    }

    // Impulsos espontáneos: por un axón si los hay, y también por el tejido de fondo.
    if (now - this.lastAmbientSpike > AMBIENT_SPIKE_MS) {
      this.lastAmbientSpike = now
      const axons = [...this.axons.values()]
      if (axons.length > 0 && this.ambientRandom() < 0.6) {
        const axon = axons[Math.floor(this.ambientRandom() * axons.length)]
        this.fireSpike(axon.curve, 0.7, 1)
      }
      const edge = this.tissueEdges[Math.floor(this.ambientRandom() * this.tissueEdges.length)]
      const scale = this.tissueRadius
      this.fireSpike(
        new THREE.LineCurve3(
          this.tissuePoints[edge[0]].clone().multiplyScalar(scale),
          this.tissuePoints[edge[1]].clone().multiplyScalar(scale),
        ),
        1.3,
        0.8,
      )
    }
  }


  /**
   * Mueve los impulsos y retira los que ya llegaron.
   *
   * @param delta - Segundos desde el cuadro anterior.
   */
  protected updateSpikes(delta: number): void {
    const matrix = new THREE.Matrix4()
    const position = new THREE.Vector3()
    const rotation = new THREE.Quaternion()
    const scale = new THREE.Vector3()
    this.spikes.forEach((spike, index) => {
      if (spike) {
        spike.progress += spike.speed * delta
        if (spike.progress >= 1) this.spikes[index] = null
      }
      const active = this.spikes[index]
      if (active) {
        active.curve.getPoint(active.progress, position)
        // Crece al salir y se apaga al llegar, para que no aparezca de golpe.
        scale.setScalar(active.size * Math.sin(active.progress * Math.PI) ** 0.5)
      } else {
        position.set(0, 0, 0)
        scale.setScalar(0)
      }
      this.spikeMesh.setMatrixAt(index, matrix.compose(position, rotation, scale))
    })
    this.spikeMesh.instanceMatrix.needsUpdate = true
  }


  /**
   * Actualiza el crecimiento y el brillo de cada neurona y axón.
   *
   * @param now - Momento actual.
   * @param glow - Qué tan encendido sigue el último recuerdo.
   */
  protected updateNeurons(now: number, glow: number): void {
    const ids = this.recall?.ids
    const flicker = this.reducedMotion ? 1 : 0.8 + Math.sin(now / 170) * 0.2

    for (const [id, neuron] of this.neurons) {
      // Crece desde cero con una salida suave.
      const growth = this.reducedMotion ? 1 : THREE.MathUtils.clamp((now - neuron.born) / GROWTH_MS, 0, 1)
      const eased = 1 - (1 - growth) ** 3
      neuron.group.visible = growth > 0
      neuron.group.scale.setScalar(Math.max(eased, 0.001))

      // Late apenas, cada una a su propio ritmo.
      const breath = this.reducedMotion ? 1 : 1 + Math.sin(now / 900 + id * 1.7) * 0.035
      neuron.soma.scale.setScalar(neuron.radius * breath)

      // Se enciende al evocarse o al pasar el cursor por encima.
      const lit = glow > 0 && Boolean(ids?.includes(id)) ? glow * flicker : 0
      const hovered = id === this.hoveredId || id === this.selectedId ? 0.5 : 0
      neuron.soma.material.emissiveIntensity = 0.42 + hovered + lit * 3.6
      neuron.dendrites.material.emissiveIntensity = 0.22 + hovered * 0.6 + lit * 1.8
    }

    for (const axon of this.axons.values()) {
      // El axón crece de un extremo a otro mostrando más triángulos en cada cuadro.
      const growth = this.reducedMotion ? 1 : THREE.MathUtils.clamp((now - axon.born) / GROWTH_MS, 0, 1)
      const indexCount = axon.mesh.geometry.index?.count ?? 0
      const shown = Math.floor(indexCount * growth)
      axon.mesh.geometry.setDrawRange(0, shown - (shown % 3))
      axon.mesh.visible = growth > 0

      // Brilla si toca alguna neurona evocada, y más si une dos.
      const touches = Number(Boolean(ids?.includes(axon.source))) + Number(Boolean(ids?.includes(axon.target)))
      const lit = glow * touches * 0.5
      axon.mesh.material.color.setScalar(0.9 + lit * 3)
      axon.mesh.material.opacity = Math.min(1, 0.4 + axon.strength * 0.4 + lit * 0.6)
    }
  }


  /**
   * Mueve la cámara hacia la neurona elegida o el centro, y ajusta su distancia si hace falta.
   *
   * @param delta - Segundos desde el cuadro anterior.
   */
  protected updateCamera(delta: number): void {
    const easing = this.reducedMotion ? 1 : 1 - Math.exp(-delta * 3)

    // Mueve el punto de mira junto con la cámara, para no cambiar el ángulo del usuario.
    const selected = this.selectedId === null ? undefined : this.neurons.get(this.selectedId)
    const focus = selected?.group.position ?? new THREE.Vector3()
    const shift = focus.clone().sub(this.controls.target).multiplyScalar(easing)
    this.controls.target.add(shift)
    this.camera.position.add(shift)

    // Se aleja o se acerca hasta encuadrar todo, salvo que el usuario ya haya tomado el control.
    if (this.fitting) {
      const offset = this.camera.position.clone().sub(this.controls.target)
      const distance = THREE.MathUtils.lerp(offset.length(), this.fitDistance(), easing)
      this.camera.position.copy(this.controls.target).add(offset.setLength(distance))
      if (Math.abs(distance - this.fitDistance()) < 1) this.fitting = false
    }

    this.controls.autoRotate =
      !this.reducedMotion && !this.dragging && this.hoveredId === null && this.selectedId === null
    this.controls.update(delta)

    // El tejido cambia de tamaño poco a poco si el cerebro crece.
    const tissueScale = THREE.MathUtils.lerp(this.tissue.scale.x, this.tissueRadius, easing)
    this.tissue.scale.setScalar(tissueScale)

    // El anillo de selección siempre mira a la cámara.
    this.selectionRing.visible = Boolean(selected)
    if (selected) {
      this.selectionRing.position.copy(selected.group.position)
      this.selectionRing.quaternion.copy(this.camera.quaternion)
      this.selectionRing.scale.setScalar(selected.radius)
    }
  }

}
