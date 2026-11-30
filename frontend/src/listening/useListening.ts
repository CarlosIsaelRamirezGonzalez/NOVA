/** El micrófono del servidor: encenderlo, recordar la elección y cerrarlo mientras Nova habla. */

import { useCallback, useEffect, useRef, useState } from 'react'
import type { ClientMessage, ListenState } from '../connection/protocol'
import type { Phase } from '../connection/turn'

/** Funciones que agrega la app de escritorio; en el navegador no existen. */
type DesktopBridge = { requestMicrophone: () => Promise<boolean> }

/** Dónde se recuerda si el micrófono estaba encendido. */
const LISTEN_STORAGE_KEY = 'nova-listen-enabled'
/** Espera antes de reabrir el micrófono, para no captar el final de su propia voz. */
const MIC_REOPEN_DELAY_MS = 350

/**
 * Lee si el micrófono estaba encendido.
 *
 * @returns Lo guardado; apagado si no hay nada o no se puede leer.
 */
function readListenPreference(): boolean {
  try {
    return localStorage.getItem(LISTEN_STORAGE_KEY) === 'on'
  } catch {
    return false
  }
}

/** Lo que necesita del resto de la conversación. */
type ListeningOptions = {
  /** Manda un mensaje al servidor; devuelve si se pudo. */
  send: (message: ClientMessage) => boolean
  /** Prepara el audio, aprovechando el clic que enciende el micrófono. */
  unlockAudio: () => void
  /** En qué va el turno: el micrófono solo se abre en reposo. */
  phase: Phase
  /** Si la cámara está encendida; viaja junto con la apertura del micrófono. */
  cameraOn: boolean
  /** Si hay conexión; al reconectar se vuelve a avisar del estado. */
  connected: boolean
}

/**
 * Lleva el micrófono del servidor.
 *
 * @param options - Cómo hablar con el servidor y en qué va la conversación.
 * @returns Si está encendido, en qué va la escucha y cómo cambiarlo.
 */
export function useListening({ send, unlockAudio, phase, cameraOn, connected }: ListeningOptions) {
  const [listenEnabled, setListenEnabled] = useState(readListenPreference)
  const [listenState, setListenState] = useState<ListenState>('off')
  // Se lee dentro del WebSocket sin volver a crearlo.
  const latestListenEnabled = useRef(listenEnabled)

  // Si estaba encendido, sigue encendido después de recargar o reconectar.
  const announce = useCallback(() => {
    if (latestListenEnabled.current) send({ type: 'listen', enabled: true })
  }, [send])

  // Enciende o apaga el micrófono y recuerda la elección.
  const toggleListening = useCallback(async () => {
    const next = !latestListenEnabled.current
    if (next) {
      unlockAudio()
      const bridge = (window as unknown as { novaDesktop?: DesktopBridge }).novaDesktop
      if (bridge && !(await bridge.requestMicrophone())) {
        setListenState('error')
        return
      }
    }
    latestListenEnabled.current = next
    setListenEnabled(next)
    if (!next) setListenState('off')
    try {
      localStorage.setItem(LISTEN_STORAGE_KEY, next ? 'on' : 'off')
    } catch {
      // Sin almacenamiento, solo dura hasta recargar.
    }
    send({ type: 'listen', enabled: next })
  }, [send, unlockAudio])

  // Si se cambia en otra ventana, esta se entera: comparten el mismo micrófono.
  useEffect(() => {
    // Copia el estado del micrófono que guardó otra ventana.
    const onStorage = (event: StorageEvent) => {
      if (event.key !== LISTEN_STORAGE_KEY) return
      const enabled = event.newValue === 'on'
      latestListenEnabled.current = enabled
      setListenEnabled(enabled)
    }
    addEventListener('storage', onStorage)
    return () => removeEventListener('storage', onStorage)
  }, [])

  // El micrófono se cierra mientras Nova responde, para que no se oiga a sí misma.
  useEffect(() => {
    // Abre o cierra el paso del audio en el servidor.
    const gate = () => send({ type: 'mic_gate', open: phase === 'idle', camera_on: cameraOn })
    if (phase !== 'idle') {
      gate()
      return
    }
    const timer = setTimeout(gate, MIC_REOPEN_DELAY_MS)
    return () => clearTimeout(timer)
  }, [phase, cameraOn, connected, send])

  return { listenEnabled, listenState, setListenState, toggleListening, announce }
}
