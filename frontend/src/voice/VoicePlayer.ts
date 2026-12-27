/** Reproduce la voz de Nova frase por frase, en orden, y mide su volumen para mover la boca. */

/** Lo que el reproductor avisa a quien lo usa. */
export type VoiceHandlers = {
  /** Empezó a sonar una frase. */
  onStart: () => void
  /** Ya sonó, o falló, todo lo que había en cola. */
  onDrained: () => void
}

/** Cola de audio con Web Audio: cada frase empieza justo cuando termina la anterior. */
export class VoicePlayer {
  private context: AudioContext | null = null
  private analyser: AnalyserNode | null = null
  private samples: Uint8Array<ArrayBuffer> | null = null
  private readonly sources = new Set<AudioBufferSourceNode>()
  // Decodificar es asíncrono: encadenarlo mantiene el orden de las frases.
  private decoding: Promise<void> = Promise.resolve()
  private playAt = 0
  private pending = 0
  // Sube con cada corte: el audio que aún se esté decodificando ya no debe sonar.
  private generation = 0
  private readonly handlers: VoiceHandlers

  /**
   * Prepara el reproductor sin tocar el audio del navegador todavía.
   *
   * @param handlers - Quién se entera de cuándo empieza a sonar y cuándo se vacía la cola.
   */
  constructor(handlers: VoiceHandlers) {
    this.handlers = handlers
  }

  /** Si no queda ninguna frase por sonar. */
  get isSilent(): boolean {
    return this.pending === 0
  }

  /** Prepara el audio; los navegadores solo lo permiten después de un clic o tecla del usuario. */
  unlock(): void {
    if (!this.context) {
      const context = new AudioContext()
      const node = context.createAnalyser()
      node.fftSize = 1024
      node.connect(context.destination)
      this.context = context
      this.analyser = node
      this.samples = new Uint8Array(new ArrayBuffer(node.fftSize))
    }
    void this.context.resume()
  }

  /** Un tono corto avisa que la llamaron y que ya puede hablar. */
  playWakeSound(): void {
    const context = this.context
    if (!context) return
    const oscillator = context.createOscillator()
    const volume = context.createGain()
    oscillator.frequency.value = 880
    volume.gain.setValueAtTime(0.08, context.currentTime)
    volume.gain.exponentialRampToValueAtTime(0.001, context.currentTime + 0.18)
    oscillator.connect(volume).connect(context.destination)
    oscillator.start()
    oscillator.stop(context.currentTime + 0.18)
  }

  /**
   * Programa una frase justo después de la anterior.
   *
   * @param bytes - El MP3 de la frase.
   */
  enqueue(bytes: ArrayBuffer): void {
    // En la app de escritorio no hace falta un clic para sonar: se prepara aquí si otra ventana
    // heredó el micrófono. En el navegador sigue siendo necesario, y sin él no hay dónde reproducir.
    if (!this.context && 'novaDesktop' in window) this.unlock()
    const context = this.context
    const output = this.analyser
    if (!context || !output) return
    // Al despertar la Mac el audio puede quedar en pausa: sin esto, Nova nunca terminaría de hablar.
    if (context.state !== 'running') void context.resume()
    const generation = this.generation

    // Cuenta la frase hasta que termine de sonar o falle.
    this.pending += 1
    // Descuenta la frase y avisa si ya no queda ninguna.
    const settle = () => {
      this.pending = Math.max(0, this.pending - 1)
      if (this.pending === 0) this.handlers.onDrained()
    }

    this.decoding = this.decoding.then(async () => {
      try {
        const buffer = await context.decodeAudioData(bytes)
        if (generation !== this.generation) return
        const source = context.createBufferSource()
        source.buffer = buffer
        source.connect(output)
        source.onended = () => {
          this.sources.delete(source)
          settle()
        }
        this.sources.add(source)
        const start = Math.max(context.currentTime + 0.02, this.playAt)
        source.start(start)
        this.playAt = start + buffer.duration
        this.handlers.onStart()
      } catch (cause) {
        console.error('No se pudo reproducir un fragmento', cause)
        settle()
      }
    })
  }

  /** Calla lo que esté sonando y vacía la cola, por ejemplo si se pierde la conexión. */
  stop(): void {
    // Lo que aún se esté decodificando tampoco debe sonar después.
    this.generation += 1
    for (const source of this.sources) {
      source.onended = null
      source.stop()
    }
    this.sources.clear()
    this.pending = 0
    this.playAt = 0
  }

  /** Corta a Nova: calla y descarta también las frases que aún se estén decodificando. */
  cancel(): void {
    this.stop()
  }

  /**
   * Mide el volumen actual de la voz.
   *
   * @returns El nivel RMS de la señal; 0 si no está sonando nada.
   */
  level(): number {
    const node = this.analyser
    const data = this.samples
    if (!node || !data || this.sources.size === 0) return 0
    node.getByteTimeDomainData(data)
    let sum = 0
    for (const sample of data) {
      const centered = (sample - 128) / 128
      sum += centered * centered
    }
    return Math.sqrt(sum / data.length)
  }
}
