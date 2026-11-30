/** La ventana flotante de la app de escritorio: solo Nova, su estado y lo último que dijo. */

import type { ReactNode } from 'react'

/** Si se ve y cómo reacciona al cursor; viene de `useWidgetPresence`. */
type Presence = { entered: boolean; noteHover: () => void; endHover: () => void }

/** Propiedades de {@link WidgetScreen}. */
type Props = {
  presence: Presence
  isTakingPhoto: boolean
  listenEnabled: boolean
  notice: string | null
  busy: boolean
  onInterrupt: () => void
  // El personaje ya armado.
  sprite: ReactNode
}

/**
 * Muestra la ventana flotante; los botones aparecen al pasar el cursor o al navegar con el teclado.
 *
 * @param props - Presencia, foto en curso, micrófono, aviso, si responde y el personaje.
 * @returns La ventana.
 */
export function WidgetScreen({ presence, isTakingPhoto, listenEnabled, notice, busy, onInterrupt, sprite }: Props) {
  return (
    <main
      onPointerMove={presence.noteHover}
      onPointerLeave={presence.endHover}
      className={`nova-presence group relative flex h-dvh flex-col items-center overflow-hidden px-2 pb-2 ${
        presence.entered ? '' : 'nova-away'
      }`}
    >
      {/* Un punto discreto indica que el micrófono está abierto, aunque los botones estén ocultos */}
      {isTakingPhoto && (
        <span role="img" aria-label="Cámara encendida para tomar una foto" className="absolute top-3 left-3 size-3 rounded-full bg-alert" />
      )}
      {listenEnabled && (
        <span role="img" aria-label="Micrófono encendido" className="absolute top-3 right-3 size-2 rounded-full bg-glow" />
      )}
      <div className="min-h-0 w-full flex-1">{sprite}</div>
      {notice && (
        <p role="alert" className="mb-1 rounded-lg bg-night/90 px-2 py-1 text-center text-xs text-alert">
          {notice}
        </p>
      )}
      {/* Solo se ve Nova: los botones aparecen al pasar el cursor o al navegar con el teclado */}
      <div className="absolute bottom-2 flex flex-wrap items-center justify-center gap-1 rounded-full bg-night/80 p-1 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
        {busy && (
          <button
            type="button"
            onClick={onInterrupt}
            className="rounded-full border border-line px-3 py-1 font-pixel text-sm text-cream outline-none hover:bg-panel focus-visible:border-glow"
          >
            Parar
          </button>
        )}
        <button
          type="button"
          onClick={() => window.open('/', 'nova-full')}
          className="rounded-full border border-line px-3 py-1 font-pixel text-sm text-cream outline-none hover:bg-panel focus-visible:border-glow"
        >
          Abrir
        </button>
      </div>
    </main>
  )
}
