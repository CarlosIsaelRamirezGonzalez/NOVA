/** La red de recuerdos de la escena: neuronas, axones y el encuadre que los abarca. */

import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, forceZ } from 'd3-force-3d'
import * as THREE from 'three'
import type { Brain, BrainMemory } from '@/connection/protocol'
import { GROWTH_MS, SOMA_RADIUS, IMPORTANCE_RADIUS, TISSUE_MIN_RADIUS, EMOTION_COLORS, type LayoutNode, type LayoutLink, type Neuron, type Axon, seededRandom, randomDirection, dominantEmotion } from '@/brain/scene/shared'
import { buildSomaGeometry, buildDendritesGeometry } from '@/brain/scene/geometry'
import { SceneBase } from '@/brain/scene/SceneBase'

/** Las neuronas y los axones: los crea, los acomoda y los quita conforme cambian los recuerdos. */
export abstract class SceneNetwork extends SceneBase {

  /**
   * Actualiza las neuronas y los axones con los recuerdos actuales. Solo toca lo que
   * cambió: las neuronas existentes no se mueven, y las nuevas crecen en su lugar.
   *
   * @param brain - Recuerdos y conexiones enviados por el servidor.
   */
  setBrain(brain: Brain): void {
    const now = performance.now()

    // Retira lo olvidado y lo que ya no existe.
    const memoryIds = new Set(brain.memories.map((memory) => memory.id))
    for (const [id, neuron] of this.neurons) {
      if (!memoryIds.has(id)) this.removeNeuron(id, neuron)
    }

    // Crea las neuronas nuevas y actualiza las que cambiaron de color o tamaño.
    const added: Neuron[] = []
    brain.memories.forEach((memory, index) => {
      const existing = this.neurons.get(memory.id)
      const appearance = `${dominantEmotion(memory)}:${memory.importance}`
      if (existing?.appearance === appearance) {
        existing.memory = memory
        return
      }
      if (existing) this.removeNeuron(memory.id, existing)
      const neuron = this.createNeuron(memory, appearance, existing, now + Math.min(index * 45, 900))
      this.neurons.set(memory.id, neuron)
      if (!existing) added.push(neuron)
    })

    // Conserva solo las conexiones cuyas dos neuronas existen, sin repetir pares.
    const links = new Map<string, Brain['links'][number]>()
    for (const link of brain.links) {
      if (this.neurons.has(link.source) && this.neurons.has(link.target)) {
        links.set(this.axonKey(link.source, link.target), link)
      }
    }

    this.placeNewNeurons(added, [...links.values()])

    // Quita los axones que ya no existen y hace crecer los nuevos, después de sus neuronas.
    for (const [key, axon] of this.axons) {
      if (!links.has(key)) this.removeAxon(key, axon)
    }
    for (const [key, link] of links) {
      if (!this.axons.has(key)) this.axons.set(key, this.createAxon(link, now + GROWTH_MS * 0.5))
    }

    this.fitToBrain()
  }


  /**
   * Crea una neurona.
   *
   * @param memory - Recuerdo que representa.
   * @param appearance - Clave de su color y tamaño.
   * @param replaced - Neurona a la que sustituye, para conservar su lugar.
   * @param born - Momento en que empieza a crecer.
   * @returns La neurona, ya añadida a la escena.
   */
  protected createNeuron(memory: BrainMemory, appearance: string, replaced: Neuron | undefined, born: number): Neuron {
    const radius = SOMA_RADIUS + memory.importance * IMPORTANCE_RADIUS
    const random = seededRandom(memory.id * 2654435761)
    const color = new THREE.Color(EMOTION_COLORS[dominantEmotion(memory)])

    // Cuerpo brillante.
    const soma = new THREE.Mesh(
      buildSomaGeometry(random),
      new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: 0.42,
        roughness: 0.42,
        metalness: 0.05,
      }),
    )
    soma.scale.setScalar(radius)

    // Dendritas del mismo color, más apagadas.
    const dendrites = new THREE.Mesh(
      buildDendritesGeometry(radius, random),
      new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.22, roughness: 0.6 }),
    )

    const group = new THREE.Group()
    group.add(soma, dendrites)
    this.brainGroup.add(group)

    const layout: LayoutNode = replaced?.layout ?? { id: memory.id, radius }
    if (replaced) group.position.set(layout.x ?? 0, layout.y ?? 0, layout.z ?? 0)

    return { memory, appearance, layout, radius, born, group, soma, dendrites }
  }


  /**
   * Coloca las neuronas nuevas sin mover las que ya estaban, para que el cerebro
   * no se reacomode cada vez que Nova aprende algo.
   *
   * @param added - Neuronas sin posición todavía.
   * @param links - Conexiones vigentes.
   */
  protected placeNewNeurons(added: Neuron[], links: Brain['links']): void {
    if (added.length === 0) return
    const newIds = new Set(added.map((neuron) => neuron.memory.id))
    const nodes: LayoutNode[] = []

    // Fija las antiguas en su lugar; las nuevas nacen cerca de un recuerdo parecido.
    for (const neuron of this.neurons.values()) {
      const node = neuron.layout
      if (!newIds.has(node.id)) {
        node.fx = node.x
        node.fy = node.y
        node.fz = node.z
      } else {
        const relative = links
          .filter((link) => link.source === node.id || link.target === node.id)
          .map((link) => this.neurons.get(link.source === node.id ? link.target : link.source))
          .find((other) => other && !newIds.has(other.memory.id))
        const random = seededRandom(node.id)
        node.x = (relative?.layout.x ?? 0) + (random() - 0.5) * 40
        node.y = (relative?.layout.y ?? 0) + (random() - 0.5) * 40
        node.z = (relative?.layout.z ?? 0) + (random() - 0.5) * 40
      }
      nodes.push(node)
    }

    // Los recuerdos se repelen, los parecidos se atraen, y todos se quedan cerca del centro.
    const layoutLinks: LayoutLink[] = links.map(({ source, target, strength }) => ({ source, target, strength }))
    forceSimulation(nodes, 3)
      .stop()
      .force(
        'link',
        forceLink<LayoutNode, LayoutLink>(layoutLinks)
          .id((node) => node.id)
          .distance((link) => 125 - link.strength * 70)
          .strength((link) => link.strength * 0.55),
      )
      .force('charge', forceManyBody().strength(-210))
      .force('collide', forceCollide<LayoutNode>((node) => node.radius * 3 + 12))
      .force('x', forceX(0).strength(0.045))
      .force('y', forceY(0).strength(0.06))
      .force('z', forceZ(0).strength(0.045))
      .tick(280)

    for (const neuron of added) {
      neuron.group.position.set(neuron.layout.x ?? 0, neuron.layout.y ?? 0, neuron.layout.z ?? 0)
    }
  }


  /**
   * Crea un axón curvo entre dos neuronas, con un degradado de la emoción de una a la de la otra.
   *
   * @param link - Conexión que representa.
   * @param born - Momento en que empieza a crecer.
   * @returns El axón, ya añadido a la escena.
   */
  protected createAxon(link: Brain['links'][number], born: number): Axon {
    const source = this.neurons.get(link.source)
    const target = this.neurons.get(link.target)
    if (!source || !target) throw new Error('Axon without neuron')
    const start = source.group.position
    const end = target.group.position

    // Traza una curva que se desvía de la recta, con forma repetible para cada par.
    const random = seededRandom(link.source * 73856093 + link.target * 19349663)
    const reach = start.distanceTo(end)
    // Punto intermedio del axón, desviado al azar para que no salga recto.
    const bend = (at: number) =>
      start.clone().lerp(end, at).addScaledVector(randomDirection(random), reach * 0.13)
    const curve = new THREE.CatmullRomCurve3([start.clone(), bend(1 / 3), bend(2 / 3), end.clone()])

    // Los parecidos más fuertes se ven como axones más gruesos.
    const tubularSegments = 40
    const radialSegments = 6
    const geometry = new THREE.TubeGeometry(
      curve,
      tubularSegments,
      0.22 + link.strength * 0.5,
      radialSegments,
      false,
    )

    // Pinta cada anillo del tubo: empieza con el color de una neurona y acaba con el de la otra.
    const startColor = new THREE.Color(EMOTION_COLORS[dominantEmotion(source.memory)])
    const endColor = new THREE.Color(EMOTION_COLORS[dominantEmotion(target.memory)])
    const colors = new Float32Array(geometry.getAttribute('position').count * 3)
    const color = new THREE.Color()
    for (let ring = 0; ring <= tubularSegments; ring += 1) {
      color.lerpColors(startColor, endColor, ring / tubularSegments)
      for (let side = 0; side <= radialSegments; side += 1) {
        color.toArray(colors, (ring * (radialSegments + 1) + side) * 3)
      }
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))

    const material = new THREE.MeshBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: 0.4 + link.strength * 0.4,
      depthWrite: false,
    })
    const mesh = new THREE.Mesh(geometry, material)
    this.brainGroup.add(mesh)

    return { source: link.source, target: link.target, strength: link.strength, born, curve, mesh }
  }


  /**
   * Quita una neurona de la escena y libera su memoria.
   *
   * @param id - Identificador del recuerdo.
   * @param neuron - Neurona a quitar.
   */
  protected removeNeuron(id: number, neuron: Neuron): void {
    this.brainGroup.remove(neuron.group)
    neuron.soma.geometry.dispose()
    neuron.soma.material.dispose()
    neuron.dendrites.geometry.dispose()
    neuron.dendrites.material.dispose()
    this.neurons.delete(id)
  }


  /**
   * Quita un axón de la escena y libera su memoria.
   *
   * @param key - Clave del axón.
   * @param axon - Axón a quitar.
   */
  protected removeAxon(key: string, axon: Axon): void {
    this.brainGroup.remove(axon.mesh)
    axon.mesh.geometry.dispose()
    axon.mesh.material.dispose()
    this.axons.delete(key)
  }


  /** Ajusta el tejido, la niebla y el encuadre al tamaño que ocupan los recuerdos. */
  protected fitToBrain(): void {
    let bound = 0
    for (const neuron of this.neurons.values()) {
      bound = Math.max(bound, neuron.group.position.length() + neuron.radius * 4)
    }
    this.tissueRadius = Math.max(TISSUE_MIN_RADIUS, bound * 1.15)
    this.controls.maxDistance = this.tissueRadius * 7
    if (this.scene.fog instanceof THREE.FogExp2) {
      this.scene.fog.density = 0.19 / this.tissueRadius
    }
    this.fitting = true
  }


  /**
   * Calcula a qué distancia debe estar la cámara para que todo el cerebro quepa.
   *
   * @returns La distancia.
   */
  protected fitDistance(): number {
    const vertical = THREE.MathUtils.degToRad(this.camera.fov) / 2
    const horizontal = Math.atan(Math.tan(vertical) * this.camera.aspect)
    return (this.tissueRadius * 1.08) / Math.sin(Math.min(vertical, horizontal))
  }


  /**
   * Calcula dónde aparece una neurona en la pantalla.
   *
   * @param neuron - Neurona.
   * @returns Posición y radio en píxeles, o `undefined` si queda detrás de la cámara.
   */
  protected toScreen(neuron: Neuron): { x: number; y: number; radius: number; depth: number } | undefined {
    const world = neuron.group.position
    const depth = world.distanceTo(this.camera.position)
    const projected = world.clone().project(this.camera)
    if (projected.z > 1) return undefined
    const height = this.stage.clientHeight
    const scale = height / 2 / Math.tan(THREE.MathUtils.degToRad(this.camera.fov) / 2)
    return {
      x: ((projected.x + 1) / 2) * this.stage.clientWidth,
      y: ((1 - projected.y) / 2) * height,
      radius: (neuron.radius * scale) / depth,
      depth,
    }
  }

}
