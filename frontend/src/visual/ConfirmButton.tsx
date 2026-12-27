/** Botón para borrar algo que no se puede deshacer: el primer clic pregunta y el segundo borra. */

import { useState } from 'react'

/** Lo que necesita el botón. */
type ConfirmButtonProps = {
  /** Texto del botón antes de confirmar. */
  label: string
  /** Texto del botón que confirma. */
  confirmLabel: string
  /** Se llama solo si se confirma. */
  onConfirm: () => void
}

const ALERT_BUTTON =
  'shrink-0 rounded-full border border-alert px-3 py-1 font-pixel text-sm text-alert outline-none hover:bg-panel focus-visible:border-glow'
const QUIET_BUTTON =
  'shrink-0 rounded-full border border-line px-3 py-1 font-pixel text-sm text-cream outline-none hover:bg-panel focus-visible:border-glow'

/**
 * Pide confirmación antes de borrar, como la lista de recuerdos del cerebro.
 *
 * @param props - Los textos del botón y qué hacer al confirmar.
 * @returns El botón, o la pregunta con "Sí" y "No".
 */
export function ConfirmButton({ label, confirmLabel, onConfirm }: ConfirmButtonProps) {
  const [asking, setAsking] = useState(false)

  if (!asking) {
    return (
      <button type="button" onClick={() => setAsking(true)} className={ALERT_BUTTON}>
        {label}
      </button>
    )
  }
  return (
    <span className="flex shrink-0 gap-2">
      <button
        type="button"
        onClick={() => {
          setAsking(false)
          onConfirm()
        }}
        className={ALERT_BUTTON}
      >
        {confirmLabel}
      </button>
      <button type="button" onClick={() => setAsking(false)} className={QUIET_BUTTON}>
        No
      </button>
    </span>
  )
}
