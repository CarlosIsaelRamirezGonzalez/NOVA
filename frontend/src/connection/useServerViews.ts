/** Las vistas que no son conversación: el cerebro, los gastos, "Cómo te ve" y qué puede el servidor. */

import { useCallback, useState } from 'react'
import type { Brain, Capabilities, ClientMessage, Recall, ServerEvent, Usage, VisualProfile } from '@/connection/protocol'

/**
 * Guarda lo que muestra cada vista y las peticiones para llenarla o borrar algo.
 *
 * Estas peticiones se atienden aunque Nova esté respondiendo.
 *
 * @param post - Manda un mensaje al servidor; devuelve si se pudo.
 * @returns Lo que muestra cada vista, cómo pedirlo y cómo atender sus eventos.
 */
export function useServerViews(post: (message: ClientMessage) => boolean) {
  const [brain, setBrain] = useState<Brain | null>(null)
  const [recall, setRecall] = useState<Recall | null>(null)
  const [usage, setUsage] = useState<Usage | null>(null)
  const [visualProfile, setVisualProfile] = useState<VisualProfile | null>(null)
  // Hasta que el servidor lo diga, no se muestra nada que quizá no pueda hacer.
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)

  // Atiende los eventos de las vistas; devuelve si el evento era de ellas.
  const handleViewEvent = useCallback((event: ServerEvent): boolean => {
    switch (event.type) {
      case 'capabilities':
        setCapabilities({ microphone: event.microphone, desktop: event.desktop, faces: event.faces })
        return true
      case 'brain':
        setBrain({ memories: event.memories, links: event.links, mood: event.mood })
        return true
      case 'recall':
        setRecall({ ids: event.memory_ids, at: performance.now() })
        return true
      case 'usage':
        setUsage(event)
        return true
      case 'visual_profile':
        setVisualProfile(event)
        return true
      default:
        return false
    }
  }, [])

  const requestBrain = useCallback(() => post({ type: 'brain' }), [post])
  const requestUsage = useCallback(() => post({ type: 'usage' }), [post])
  const requestVisualProfile = useCallback(() => post({ type: 'visual_profile' }), [post])
  // Sin indicar cuál, borra todas las observaciones.
  const forgetVisual = useCallback(
    (observationId: number | null) => post({ type: 'forget_visual', observation_id: observationId }),
    [post],
  )
  const forgetFace = useCallback(() => post({ type: 'forget_face' }), [post])
  // El servidor responde con el cerebro actualizado.
  const forgetMemory = useCallback((memoryId: number) => post({ type: 'forget_memory', memory_id: memoryId }), [post])

  return {
    brain, recall, usage, visualProfile, capabilities, handleViewEvent,
    requestBrain, requestUsage, requestVisualProfile, forgetVisual, forgetFace, forgetMemory,
  }
}
