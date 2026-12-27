/** El estado del turno de conversación tal como lo ve la interfaz. */

import { useCallback, useRef, useState } from 'react'
import { addMessage, markInterrupted, type Message } from '@/chat/messages'
import type { Phase, WebSearchStage } from '@/connection/turn'

/**
 * Guarda la fase del turno, el chat, los contadores de reacciones y lo pendiente del navegador.
 *
 * @returns Los valores, sus setters y las referencias que se leen dentro del WebSocket.
 */
export function useTurnState() {
  const [phase, setPhase] = useState<Phase>('idle')
  const [messages, setMessages] = useState<Message[]>([])
  const [error, setError] = useState<string | null>(null)
  const [connected, setConnected] = useState(false)
  // La compu aparece al buscar y se queda mientras Nova te cuenta lo que encontró.
  const [webSearch, setWebSearch] = useState<WebSearchStage>('none')
  // Cada contador lanza una reacción del personaje al subir.
  const [calmCount, setCalmCount] = useState(0)
  const [greetCount, setGreetCount] = useState(0)
  const [photoCount, setPhotoCount] = useState(0)
  const [interruptCount, setInterruptCount] = useState(0)
  const [isTakingPhoto, setIsTakingPhoto] = useState(false)
  const [photosRemaining, setPhotosRemaining] = useState<number | null>(null)
  // Lo que Nova quiere hacer en el navegador y necesita mi sí, mientras espera la respuesta.
  const [confirmation, setConfirmation] = useState<string | null>(null)
  const answerConfirmation = useRef<((accepted: boolean) => void) | null>(null)
  const nextId = useRef(0)
  const newId = useCallback(() => nextId.current++, [])
  // Si el servidor ya terminó el turno; Nova vuelve al reposo cuando además termina de sonar.
  const turnFinished = useRef(true)
  // Tras interrumpir, lo que siga llegando es del turno cortado hasta que el servidor confirme.
  const discarding = useRef(false)

  // Al conectar, lo que llegue ya no es de un turno cortado.
  const connectionOpened = useCallback(() => {
    discarding.current = false
    setConnected(true)
    setError(null)
  }, [])

  // Sin conexión, nadie espera la respuesta: lo pendiente cuenta como un no.
  const connectionClosed = useCallback(() => {
    setConnected(false)
    setWebSearch('none')
    turnFinished.current = true
    setPhase('idle')
    answerConfirmation.current?.(false)
    answerConfirmation.current = null
    setConfirmation(null)
  }, [])

  // Empieza el turno de un mensaje que escribí o dicté.
  const startUserTurn = useCallback((text: string) => {
    setError(null)
    turnFinished.current = false
    setPhase('thinking')
    setMessages((current) => addMessage(current, 'user', text, newId))
  }, [newId])

  // Corta el turno sin esperar al servidor y marca en el chat hasta dónde alcanzó a llegar.
  const cutTurn = useCallback(() => {
    discarding.current = true
    setWebSearch('none')
    turnFinished.current = true
    setPhase('idle')
    setInterruptCount((count) => count + 1)
    setMessages(markInterrupted)
  }, [])

  // Responde la pregunta pendiente del navegador.
  const answerBrowser = useCallback((accepted: boolean) => {
    answerConfirmation.current?.(accepted)
    answerConfirmation.current = null
    setConfirmation(null)
  }, [])

  return {
    connectionOpened, connectionClosed, startUserTurn, cutTurn, answerBrowser,
    phase, setPhase, messages, setMessages, error, setError, connected, setConnected, webSearch, setWebSearch,
    calmCount, setCalmCount, greetCount, setGreetCount, photoCount, setPhotoCount, interruptCount, setInterruptCount,
    isTakingPhoto, setIsTakingPhoto, photosRemaining, setPhotosRemaining, confirmation, setConfirmation,
    answerConfirmation, newId, turnFinished, discarding,
  }
}
