/** La base de la escena del cerebro: lo que se crea una vez y se libera al cerrar. */

import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import type { Recall } from '@/connection/protocol'
import { MAX_SPIKES, NIGHT_COLOR, TISSUE_COLOR, TISSUE_NEURONS, TISSUE_MIN_RADIUS, type Neuron, type Axon, type Spike, seededRandom } from '@/brain/scene/shared'
import { buildDotTexture, buildTissuePoints, connectTissue } from '@/brain/scene/geometry'

/** Base de la escena: el motor de dibujo, la cámara, el tejido de fondo y la limpieza. */
export abstract class SceneBase {

  protected readonly stage: HTMLElement
  protected readonly labels: HTMLCanvasElement
  protected readonly labelContext: CanvasRenderingContext2D | null
  protected readonly renderer: THREE.WebGLRenderer
  protected readonly composer: EffectComposer
  protected readonly scene = new THREE.Scene()
  protected readonly camera = new THREE.PerspectiveCamera(50, 1, 1, 6000)
  protected readonly controls: OrbitControls
  protected readonly observer: ResizeObserver
  protected readonly reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches

  protected readonly neurons = new Map<number, Neuron>()
  protected readonly axons = new Map<string, Axon>()
  protected readonly brainGroup = new THREE.Group()

  protected readonly tissue = new THREE.Group()
  protected readonly tissuePoints: THREE.Vector3[]
  protected readonly tissueEdges: [number, number][]
  protected readonly dotTexture = buildDotTexture()
  protected tissueRadius = TISSUE_MIN_RADIUS

  protected readonly spikes: (Spike | null)[] = new Array<Spike | null>(MAX_SPIKES).fill(null)
  protected readonly spikeMesh: THREE.InstancedMesh

  protected readonly selectionRing: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>

  protected recall: Recall | null = null
  protected selectedId: number | null = null
  protected hoveredId: number | null = null
  protected dragging = false
  protected fitting = true
  protected frame = 0
  protected lastFrame = performance.now()
  protected lastRecallSpike = 0
  protected lastAmbientSpike = 0
  protected readonly ambientRandom = seededRandom(7)

  /**
   * Prepara la escena y empieza a dibujar.
   *
   * @param stage - Elemento donde se coloca el lienzo 3D.
   * @param labels - Lienzo transparente para los textos, encima del 3D.
   * @throws Error si el navegador no puede iniciar WebGL.
   */
  constructor(stage: HTMLElement, labels: HTMLCanvasElement) {
    this.stage = stage
    this.labels = labels
    this.labelContext = labels.getContext('2d')

    // Motor de dibujo: colores de alto rango para que el brillo de los impulsos se desborde.
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' })
    this.renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2))
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.domElement.className = 'absolute inset-0 h-full w-full'
    stage.prepend(this.renderer.domElement)

    // Fondo y niebla: lo lejano se pierde en la oscuridad y da sensación de profundidad.
    this.scene.background = new THREE.Color(NIGHT_COLOR)
    this.scene.fog = new THREE.FogExp2(NIGHT_COLOR, 0.0016)
    this.scene.add(new THREE.AmbientLight('#7f8cff', 0.7))
    const light = new THREE.PointLight('#dfe4ff', 1.1, 0, 0)
    this.camera.add(light)
    this.scene.add(this.camera, this.brainGroup, this.tissue)

    // Posprocesado: el brillo difuso que hace que las neuronas parezcan encendidas.
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 })
    this.composer = new EffectComposer(this.renderer, target)
    this.composer.addPass(new RenderPass(this.scene, this.camera))
    this.composer.addPass(new UnrealBloomPass(new THREE.Vector2(1, 1), 0.5, 0.5, 0.55))
    this.composer.addPass(new OutputPass())

    // Cámara: se gira arrastrando, se acerca con la rueda y da vueltas sola cuando nadie la toca.
    this.camera.position.set(0, 40, 420)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enablePan = false
    this.controls.enableDamping = !this.reducedMotion
    this.controls.dampingFactor = 0.07
    this.controls.autoRotateSpeed = 0.45
    this.controls.minDistance = 25
    this.controls.addEventListener('start', this.handleControlStart)
    this.controls.addEventListener('end', this.handleControlEnd)

    // Tejido de fondo: neuronas decorativas que dan forma al cerebro aunque no haya recuerdos.
    const tissueRandom = seededRandom(20251104)
    this.tissuePoints = buildTissuePoints(TISSUE_NEURONS, tissueRandom)
    this.tissueEdges = connectTissue(this.tissuePoints, 3)
    this.buildTissue()

    // Impulsos eléctricos: una sola malla con muchas copias, mucho más ligera que una por impulso.
    this.spikeMesh = new THREE.InstancedMesh(
      new THREE.SphereGeometry(1, 12, 10),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(5, 5, 5) }),
      MAX_SPIKES,
    )
    this.spikeMesh.frustumCulled = false
    this.scene.add(this.spikeMesh)
    this.hideSpikes()

    // Anillo que marca la neurona elegida.
    this.selectionRing = new THREE.Mesh(
      new THREE.RingGeometry(1.5, 1.68, 64),
      new THREE.MeshBasicMaterial({ color: '#f1f1ff', side: THREE.DoubleSide, transparent: true, opacity: 0.9 }),
    )
    this.selectionRing.visible = false
    this.scene.add(this.selectionRing)

    // El dibujo sigue el tamaño de su contenedor.
    this.observer = new ResizeObserver(this.resize)
    this.observer.observe(stage)
    this.resize()
  }


  /** Detiene la animación y libera toda la memoria de la tarjeta gráfica. */
  dispose(): void {
    cancelAnimationFrame(this.frame)
    this.observer.disconnect()
    this.controls.removeEventListener('start', this.handleControlStart)
    this.controls.removeEventListener('end', this.handleControlEnd)
    this.controls.dispose()

    // Recorre la escena liberando cada geometría y material.
    this.scene.traverse((object) => {
      if (object instanceof THREE.Mesh || object instanceof THREE.LineSegments || object instanceof THREE.Points) {
        object.geometry.dispose()
        const material = object.material as THREE.Material
        material.dispose()
      }
    })
    this.spikeMesh.dispose()
    this.dotTexture.dispose()
    this.composer.dispose()

    // Suelta el contexto de inmediato: el navegador solo permite unos pocos a la vez.
    this.renderer.dispose()
    this.renderer.forceContextLoss()
    this.renderer.domElement.remove()
  }


  /** Detiene el giro automático y el encuadre mientras se arrastra. */
  protected readonly handleControlStart = () => {
    this.dragging = true
    this.fitting = false
  }


  /** Marca el final del arrastre. */
  protected readonly handleControlEnd = () => {
    this.dragging = false
  }


  /** Ajusta el dibujo y la cámara al tamaño actual del contenedor. */
  protected readonly resize = () => {
    const width = Math.max(1, this.stage.clientWidth)
    const height = Math.max(1, this.stage.clientHeight)
    const ratio = Math.min(devicePixelRatio || 1, 2)

    this.renderer.setSize(width, height, false)
    this.composer.setPixelRatio(ratio)
    this.composer.setSize(width, height)
    this.camera.aspect = width / height
    this.camera.updateProjectionMatrix()

    // Los textos se dibujan en píxeles físicos para que no se vean borrosos.
    this.labels.width = width * ratio
    this.labels.height = height * ratio
    this.labelContext?.setTransform(ratio, 0, 0, ratio, 0, 0)
  }


  /**
   * Devuelve la clave de un axón; es la misma sin importar el orden de sus extremos.
   *
   * @param first - Identificador de un recuerdo.
   * @param second - Identificador del otro recuerdo.
   * @returns La clave.
   */
  protected axonKey(first: number, second: number): string {
    return `${Math.min(first, second)}-${Math.max(first, second)}`
  }


  /** Construye los puntos y las líneas del tejido de fondo. */
  protected buildTissue(): void {
    const points = new THREE.Points(
      new THREE.BufferGeometry().setFromPoints(this.tissuePoints),
      new THREE.PointsMaterial({
        color: TISSUE_COLOR,
        map: this.dotTexture,
        size: 4.5,
        transparent: true,
        opacity: 0.55,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    )

    const segments = this.tissueEdges.flatMap(([first, second]) => [
      this.tissuePoints[first],
      this.tissuePoints[second],
    ])
    const lines = new THREE.LineSegments(
      new THREE.BufferGeometry().setFromPoints(segments),
      new THREE.LineBasicMaterial({
        color: TISSUE_COLOR,
        transparent: true,
        opacity: 0.13,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    )

    this.tissue.add(points, lines)
    this.tissue.scale.setScalar(this.tissueRadius)
  }


  /** Oculta todas las copias de los impulsos, reduciéndolas a tamaño cero. */
  protected hideSpikes(): void {
    const hidden = new THREE.Matrix4().makeScale(0, 0, 0)
    for (let index = 0; index < MAX_SPIKES; index += 1) this.spikeMesh.setMatrixAt(index, hidden)
    this.spikeMesh.instanceMatrix.needsUpdate = true
  }

}
