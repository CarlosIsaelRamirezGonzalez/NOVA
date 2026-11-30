/** Piezas sueltas de la pantalla principal: la vista previa de la cámara y la confirmación de un pago. */

import type { Ref } from 'react'

/** Propiedades de {@link CameraPreview}. */
type PreviewProps = { video: Ref<HTMLVideoElement>; photosRemaining: number | null }

/**
 * Vista previa en espejo: muestra lo que puede ver Nova.
 *
 * @param props - Dónde va el video y cuántas fotos quedan hoy.
 * @returns La vista previa.
 */
export function CameraPreview({ video, photosRemaining }: PreviewProps) {
  return (
    <figure className="fixed top-4 right-4 w-28 md:w-40">
      <video
        ref={video}
        autoPlay
        muted
        playsInline
        aria-label="Vista previa de tu cámara"
        className="w-full -scale-x-100 rounded-lg border-2 border-alert"
      />
      {photosRemaining !== null && (
        <figcaption className="mt-1 text-center font-pixel text-xs text-muted">Quedan {photosRemaining} fotos hoy</figcaption>
      )}
    </figure>
  )
}

/** Propiedades de {@link BrowserConfirmation}. */
type ConfirmationProps = { question: string; onAnswer: (accepted: boolean) => void }

/**
 * Algo que cuesta dinero en el navegador: Nova no sigue hasta que digas que sí.
 *
 * @param props - Lo que quiere hacer y qué hacer con la respuesta.
 * @returns La pregunta con sus dos botones.
 */
export function BrowserConfirmation({ question, onAnswer }: ConfirmationProps) {
  return (
    <section
      role="alertdialog"
      aria-labelledby="browser-confirmation"
      className="mb-3 flex flex-wrap items-center gap-3 rounded-2xl border border-alert bg-panel px-4 py-3"
    >
      <p id="browser-confirmation" className="min-w-0 flex-1 text-cream">
        Nova quiere: {question}. ¿Sigue?
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => onAnswer(false)}
          className="rounded-full border border-line px-4 py-2 text-sm text-cream outline-none hover:bg-line focus-visible:border-glow"
        >
          No
        </button>
        <button
          type="button"
          onClick={() => onAnswer(true)}
          autoFocus
          className="rounded-full bg-alert px-4 py-2 text-sm font-semibold text-night outline-none hover:brightness-110 focus-visible:ring-2 focus-visible:ring-cream"
        >
          Sí, hazlo
        </button>
      </div>
    </section>
  )
}
