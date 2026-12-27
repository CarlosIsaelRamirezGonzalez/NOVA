/** La escena 3D del cerebro, viva mientras la vista está abierta. */

import { useEffect, useRef, useState } from 'react'
import type { Brain, Recall } from '@/connection/protocol'
import { BrainScene } from '@/brain/brainScene'

/** Lo que la escena muestra y resalta. */
type SceneInput = { brain: Brain | null; recall: Recall | null; selected: number | null }

/**
 * Crea la escena al abrir la vista, la libera al cerrarla y le pasa los datos conforme cambian.
 *
 * @param input - El cerebro, el último recuerdo evocado y el seleccionado.
 * @returns Dónde va la escena, dónde van los textos, la escena misma y si faltó WebGL.
 */
export function useBrainScene({ brain, recall, selected }: SceneInput) {
  const stage = useRef<HTMLDivElement>(null)
  const labels = useRef<HTMLCanvasElement>(null)
  const scene = useRef<BrainScene | null>(null)
  const [webglFailed, setWebglFailed] = useState(false)

  // Crea la escena 3D al abrir la vista y la libera al cerrarla.
  useEffect(() => {
    if (!stage.current || !labels.current) return
    try {
      scene.current = new BrainScene(stage.current, labels.current)
    } catch {
      // Sin WebGL (aceleración gráfica apagada, por ejemplo) la lista sigue funcionando.
      setWebglFailed(true)
      return
    }
    return () => {
      scene.current?.dispose()
      scene.current = null
    }
  }, [])

  // Le pasa a la escena los datos conforme cambian.
  useEffect(() => {
    if (brain) scene.current?.setBrain(brain)
  }, [brain])
  useEffect(() => {
    scene.current?.setRecall(recall)
  }, [recall])
  useEffect(() => {
    scene.current?.setSelected(selected)
  }, [selected])

  return { stage, labels, scene, webglFailed }
}
