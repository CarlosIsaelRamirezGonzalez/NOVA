/** Efectos de la pantalla principal: refrescar los gastos, seguir el chat e interrumpir con Esc. */

import { useEffect, type RefObject } from 'react'
import type { Message } from '@/chat/messages'
import type { ListenState } from '@/connection/protocol'
import { IS_WIDGET } from '@/app/display'

/** Lo que necesitan los efectos de la pantalla. */
type ScreenOptions = {
  usageOpen: boolean
  busy: boolean
  requestUsage: () => void
  transcript: RefObject<HTMLDivElement | null>
  messages: Message[]
  interim: string
  notice: string | null
  interrupt: () => void
}

/** Los avisos posibles, del más al menos importante. */
type NoticeSources = {
  error: string | null
  listenState: ListenState
  micError: string | null
  cameraError: string | null
  connected: boolean
  listenEnabled: boolean
}

/**
 * Elige el aviso que se muestra: el primero que haya, del más al menos importante.
 *
 * @param sources - Error del servidor, micrófono, dictado, cámara y conexión.
 * @returns El aviso, o `null` si no hay ninguno.
 */
export function chooseNotice({ error, listenState, micError, cameraError, connected, listenEnabled }: NoticeSources): string | null {
  const listenError =
    listenState === 'error' ? 'No pude abrir el micrófono. Revisa Ajustes del Sistema > Privacidad y seguridad > Micrófono.' : null
  // Flotando no hay botón de micrófono: si se apagó, se avisa, porque oculta parecería sorda.
  const micOffNotice =
    IS_WIDGET && connected && !listenEnabled ? 'Micrófono apagado. Enciéndelo desde el icono de la barra de menú.' : null
  return error ?? listenError ?? micError ?? cameraError ?? micOffNotice
}

/**
 * Activa los efectos de la pantalla principal.
 *
 * @param options - Vistas abiertas, el chat, el aviso y cómo interrumpir.
 */
export function useScreenEffects({ usageOpen, busy, requestUsage, transcript, messages, interim, notice, interrupt }: ScreenOptions) {
  // Con los gastos abiertos, los actualiza cuando Nova termina de responder.
  useEffect(() => {
    if (usageOpen && !busy) requestUsage()
  }, [usageOpen, busy, requestUsage])

  // Mantiene visible el último mensaje, también si un aviso le quita espacio al chat.
  useEffect(() => {
    transcript.current?.scrollTo({ top: transcript.current.scrollHeight })
  }, [transcript, messages, interim, notice])

  // La tecla Esc también la interrumpe.
  useEffect(() => {
    // Interrumpe a Nova si está respondiendo.
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && busy) interrupt()
    }
    addEventListener('keydown', onKeyDown)
    return () => removeEventListener('keydown', onKeyDown)
  }, [busy, interrupt])
}
