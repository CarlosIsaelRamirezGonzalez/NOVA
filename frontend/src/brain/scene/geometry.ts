/** Geometrías de la escena: el cuerpo y las dendritas de una neurona, y el tejido de fondo. */

import * as THREE from 'three'
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { randomDirection } from '@/brain/scene/shared'

/**
 * Modela el cuerpo de una neurona: una esfera irregular, no una bola perfecta.
 *
 * @param random - Generador de números aleatorios.
 * @returns La geometría, de radio aproximado 1.
 */
export function buildSomaGeometry(random: () => number): THREE.BufferGeometry {
  // Une los vértices repetidos: así la superficie se ve suave y no se abre al deformarla.
  const sphere = new THREE.IcosahedronGeometry(1, 4)
  sphere.deleteAttribute('normal')
  sphere.deleteAttribute('uv')
  const geometry = mergeVertices(sphere)
  sphere.dispose()

  // Deforma la esfera con ondas suaves, distintas en cada neurona.
  const phase = random() * 100
  const stretch = new THREE.Vector3(0.85 + random() * 0.35, 0.85 + random() * 0.35, 0.85 + random() * 0.35)
  const positions = geometry.getAttribute('position')
  const vertex = new THREE.Vector3()
  for (let index = 0; index < positions.count; index += 1) {
    vertex.fromBufferAttribute(positions, index)
    const wave =
      Math.sin(vertex.x * 3.1 + phase) * Math.sin(vertex.y * 2.7 + phase) * Math.sin(vertex.z * 3.3 + phase)
    vertex.multiplyScalar(1 + wave * 0.22).multiply(stretch)
    positions.setXYZ(index, vertex.x, vertex.y, vertex.z)
  }
  geometry.computeVertexNormals()
  return geometry
}

/**
 * Hace crecer una dendrita y sus ramas.
 *
 * @param start - Dónde nace.
 * @param direction - Hacia dónde crece.
 * @param length - Longitud de este tramo.
 * @param thickness - Grosor de este tramo.
 * @param depth - Cuántos niveles de ramas faltan.
 * @param random - Generador de números aleatorios.
 * @param parts - Lista donde se acumulan los tramos.
 */
export function growDendrite(
  start: THREE.Vector3,
  direction: THREE.Vector3,
  length: number,
  thickness: number,
  depth: number,
  random: () => number,
  parts: THREE.BufferGeometry[],
): void {
  // Traza un tramo ondulado: cada punto se desvía un poco de la línea recta.
  const points = [start.clone()]
  const heading = direction.clone()
  for (let step = 0; step < 3; step += 1) {
    heading.addScaledVector(randomDirection(random), 0.32).normalize()
    points.push(points[step].clone().addScaledVector(heading, length / 3))
  }
  parts.push(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 7, thickness, 5, false))
  if (depth === 0) return

  // Se divide en dos ramas más cortas y delgadas.
  const tip = points[points.length - 1]
  for (let branch = 0; branch < 2; branch += 1) {
    const branchDirection = heading.clone().addScaledVector(randomDirection(random), 0.65).normalize()
    growDendrite(tip, branchDirection, length * 0.68, thickness * 0.62, depth - 1, random, parts)
  }
}

/**
 * Modela todas las dendritas de una neurona en una sola geometría.
 *
 * @param radius - Radio del cuerpo de la neurona.
 * @param random - Generador de números aleatorios.
 * @returns La geometría de las dendritas.
 */
export function buildDendritesGeometry(radius: number, random: () => number): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = []
  const count = 5 + Math.floor(random() * 3)
  for (let index = 0; index < count; index += 1) {
    const direction = randomDirection(random)
    const start = direction.clone().multiplyScalar(radius * 0.8)
    growDendrite(start, direction, radius * 2.1, radius * 0.11, 2, random, parts)
  }
  const merged = mergeGeometries(parts)
  for (const part of parts) part.dispose()
  return merged
}

/**
 * Crea la textura redonda y difusa de los puntos del tejido de fondo.
 *
 * @returns La textura.
 */
export function buildDotTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 64
  canvas.height = 64
  const context = canvas.getContext('2d')
  if (context) {
    const gradient = context.createRadialGradient(32, 32, 0, 32, 32, 32)
    gradient.addColorStop(0, 'rgba(255,255,255,1)')
    gradient.addColorStop(0.35, 'rgba(255,255,255,0.55)')
    gradient.addColorStop(1, 'rgba(255,255,255,0)')
    context.fillStyle = gradient
    context.fillRect(0, 0, 64, 64)
  }
  return new THREE.CanvasTexture(canvas)
}

/**
 * Reparte puntos en la silueta de un cerebro: dos hemisferios con un surco al centro.
 *
 * @param count - Cuántos puntos crear.
 * @param random - Generador de números aleatorios.
 * @returns Los puntos, dentro de una esfera de radio cercano a 1.
 */
export function buildTissuePoints(count: number, random: () => number): THREE.Vector3[] {
  const points: THREE.Vector3[] = []
  while (points.length < count) {
    // Toma un punto dentro de un cubo y lo acepta si cae en alguno de los hemisferios.
    const point = new THREE.Vector3(random() * 2 - 1, random() * 2 - 1, random() * 2 - 1)
    const side = point.x >= 0 ? 0.42 : -0.42
    const inside =
      ((point.x - side) / 0.56) ** 2 + (point.y / 0.72) ** 2 + (point.z / 0.92) ** 2 <= 1
    if (inside && Math.abs(point.x) > 0.04) points.push(point)
  }
  return points
}

/**
 * Une cada punto del tejido con sus vecinos más cercanos.
 *
 * @param points - Puntos del tejido.
 * @param neighbors - Cuántos vecinos conectar con cada punto.
 * @returns Pares de índices de los puntos conectados.
 */
export function connectTissue(points: THREE.Vector3[], neighbors: number): [number, number][] {
  const edges = new Set<string>()
  points.forEach((point, index) => {
    const closest = points
      .map((other, otherIndex) => ({ otherIndex, distance: point.distanceToSquared(other) }))
      .filter(({ otherIndex }) => otherIndex !== index)
      .sort((a, b) => a.distance - b.distance)
      .slice(0, neighbors)
    for (const { otherIndex } of closest) {
      edges.add(`${Math.min(index, otherIndex)}:${Math.max(index, otherIndex)}`)
    }
  })
  return [...edges].map((edge) => {
    const [first, second] = edge.split(':').map(Number)
    return [first, second]
  })
}
