/** Las vistas a pantalla completa se cierran con Esc. */

import { useEffect } from 'react'

/**
 * Cierra la vista con Esc, en lugar de interrumpir a Nova: la tecla no llega a la app.
 *
 * @param onClose - Cierra la vista.
 */
export function useEscapeToClose(onClose: () => void) {
  useEffect(() => {
    // Atrapa Esc antes que la app, que la usaría para interrumpir.
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopImmediatePropagation()
        onClose()
      }
    }
    addEventListener('keydown', onKeyDown, true)
    return () => removeEventListener('keydown', onKeyDown, true)
  }, [onClose])
}
