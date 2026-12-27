/** Componente que conecta la animación de Nova con React y el navegador. */

import { useEffect, useRef } from 'react'
import { describeBlend, type Activity, type EmotionBlend } from '@/character/emotions'
import { CANVAS_SIZE, createNovaState } from '@/character/novaState'
import { dragBridge, SpriteInput } from '@/character/spriteInput'
import { SpriteLoop, type SpriteProps } from '@/character/spriteLoop'

/** Propiedades de {@link NovaSprite}. */
type Props = {
  blend: EmotionBlend
  activity: Activity
  lookAtInput: boolean
  calmCount: number
  greetCount: number
  photoCount: number
  interruptCount: number
  getFace: () => { x: number; y: number } | null
  getLevel: () => number
}

/**
 * Escala el lienzo en múltiplos enteros de pixeles físicos: cada pixel de Nova queda igual de grande.
 *
 * @param element - Lienzo de Nova.
 * @param container - Caja que lo contiene.
 */
function fitCanvas(element: HTMLCanvasElement, container: HTMLElement) {
  const available = Math.min(container.clientWidth, container.clientHeight)
  const ratio = devicePixelRatio || 1
  const scale = Math.max(1, Math.floor((available * ratio) / CANVAS_SIZE))
  const size = (scale * CANVAS_SIZE) / ratio
  element.style.width = `${size}px`
  element.style.height = `${size}px`
}

/**
 * Muestra a Nova en un lienzo y la mantiene animada.
 *
 * @param props - Mezcla de emociones, actividad, si mira al cuadro de texto, veces que se ha
 *   calmado, fotos tomadas, interrupciones, posición de tu cara y lectura del volumen.
 * @returns El lienzo del personaje.
 */
export function NovaSprite({ getLevel, ...current }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const latest = useRef<SpriteProps>(current)

  // Guarda las propiedades actuales para que el bucle las lea sin tener que reiniciarse.
  useEffect(() => {
    latest.current = current
  })

  useEffect(() => {
    const element = canvas.current
    const container = box.current
    const context = element?.getContext('2d')
    if (!element || !container || !context) return

    const state = createNovaState()
    const observer = new ResizeObserver(() => fitCanvas(element, container))
    observer.observe(container)
    fitCanvas(element, container)
    const input = new SpriteInput(element, state)
    const loop = new SpriteLoop(state, input, () => latest.current, getLevel, { context, container })

    // Detiene todo al desmontar el componente.
    return () => {
      loop.stop()
      observer.disconnect()
      input.stop()
    }
  }, [getLevel])

  return (
    <div ref={box} className="flex h-full w-full items-center justify-center">
      <canvas
        ref={canvas}
        width={CANVAS_SIZE}
        height={CANVAS_SIZE}
        role="img"
        aria-label={`Nova: ${describeBlend(current.blend).toLowerCase() || 'tranquila'}`}
        className={`[image-rendering:pixelated] ${dragBridge ? 'cursor-grab touch-none active:cursor-grabbing' : ''}`}
      />
    </div>
  )
}
