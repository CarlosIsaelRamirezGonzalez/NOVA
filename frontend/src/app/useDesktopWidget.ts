/** La ventana flotante de la app de escritorio: lo que le avisa a Electron y lo que él le pide. */

import { useEffect, useRef } from 'react'
import { IS_WIDGET } from '@/app/display'

/** Funciones que agrega la app de escritorio; en el navegador no existen. */
type DesktopBridge = {
  pauseWander: (reason: string, paused: boolean) => void
  requestMicrophone: () => Promise<boolean>
  reportMicrophone: (enabled: boolean) => void
  onMicrophoneCommand: (handler: () => void) => () => void
}

/** Lo que necesita saber la ventana flotante. */
type WidgetOptions = {
  isAttending: boolean
  isUsingLaptop: boolean
  listenEnabled: boolean
  toggleListening: () => Promise<void>
  unlockAudio: () => void
}

/**
 * Busca el puente con la app de escritorio.
 *
 * @returns El puente, o `undefined` en el navegador.
 */
function desktopBridge(): Partial<DesktopBridge> | undefined {
  return (window as unknown as { novaDesktop?: Partial<DesktopBridge> }).novaDesktop
}

/**
 * Coordina la ventana flotante con Electron; en el navegador no hace nada.
 *
 * @param options - Si te atiende, si usa la compu, el micrófono y cómo encenderlo.
 */
export function useDesktopWidget({ isAttending, isUsingLaptop, listenEnabled, toggleListening, unlockAudio }: WidgetOptions) {
  // Mientras la ocupas se queda contigo, de frente: no se va paseando a media plática.
  useEffect(() => {
    if (!IS_WIDGET) return
    desktopBridge()?.pauseWander?.('attending', isAttending)
  }, [isAttending])

  // Con la compu abierta se queda en su lugar: no va a teclear volando.
  useEffect(() => {
    if (!IS_WIDGET) return
    desktopBridge()?.pauseWander?.('laptop', isUsingLaptop)
  }, [isUsingLaptop])

  // Flotando, siempre está atenta a su nombre; también pide el permiso del micrófono si hace falta.
  const micStarted = useRef(false)
  useEffect(() => {
    if (!IS_WIDGET || micStarted.current) return
    micStarted.current = true
    // Aquí nadie hace clic antes de que hable: sin esto, con el micrófono ya encendido se quedaba muda.
    unlockAudio()
    if (!listenEnabled) {
      void toggleListening()
      return
    }
    void desktopBridge()?.requestMicrophone?.()
  }, [listenEnabled, toggleListening, unlockAudio])

  // El micrófono de la ventana flotante se controla desde la barra de menú.
  useEffect(() => {
    if (!IS_WIDGET) return
    desktopBridge()?.reportMicrophone?.(listenEnabled)
  }, [listenEnabled])
  useEffect(() => {
    if (!IS_WIDGET) return
    return desktopBridge()?.onMicrophoneCommand?.(() => void toggleListening())
  }, [toggleListening])

  // En la ventana flotante, el fondo es transparente para que Nova flote sobre el escritorio.
  useEffect(() => {
    document.documentElement.classList.toggle('widget', IS_WIDGET)
  }, [])
}
