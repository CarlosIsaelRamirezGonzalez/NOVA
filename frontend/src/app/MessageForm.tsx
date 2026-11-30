/** El cuadro para escribirle a Nova, con los botones de dictar y de enviar o interrumpir. */

import type { FormEvent } from 'react'

/** El dictado del navegador, tal como lo usa el cuadro. */
type DictationControl = { supported: boolean; conversing: boolean; toggle: () => void }

/** Propiedades de {@link MessageForm}. */
type Props = {
  draft: string
  connected: boolean
  busy: boolean
  dictation: DictationControl
  onDraftChange: (text: string) => void
  onSubmit: (event: FormEvent) => void
  onDictate: () => void
}

/**
 * Cuadro de mensajes y botones.
 *
 * @param props - Lo escrito, la conexión, si Nova responde, el dictado y qué hacer con cada acción.
 * @returns El formulario.
 */
export function MessageForm({ draft, connected, busy, dictation, onDraftChange, onSubmit, onDictate }: Props) {
  return (
    <form onSubmit={onSubmit} className="flex items-center gap-2">
      <label htmlFor="message" className="sr-only">
        Mensaje para Nova
      </label>
      {/* Campo de texto */}
      <input
        id="message"
        value={draft}
        onChange={(event) => onDraftChange(event.target.value)}
        placeholder="Escríbele a Nova…"
        autoComplete="off"
        autoFocus
        maxLength={4000}
        className="h-12 min-w-0 flex-1 rounded-full border border-line bg-panel px-5 text-base outline-none placeholder:text-muted focus:border-glow"
      />
      {/* Conversación por voz, solo si el navegador la admite */}
      {dictation.supported && (
        <button
          type="button"
          onClick={onDictate}
          disabled={!connected}
          aria-pressed={dictation.conversing}
          className={`h-12 rounded-full border px-4 text-sm font-medium outline-none focus-visible:border-glow disabled:opacity-40 ${
            dictation.conversing ? 'border-glow bg-glow text-night' : 'border-line text-cream hover:bg-panel'
          }`}
        >
          {dictation.conversing ? 'Terminar' : 'Hablar'}
        </button>
      )}
      {/* Enviar, o interrumpir si Nova está respondiendo y no hay nada escrito */}
      <button
        type="submit"
        disabled={!connected || (!busy && !draft.trim())}
        className="h-12 rounded-full bg-glow px-5 text-sm font-semibold text-night outline-none hover:brightness-110 focus-visible:ring-2 focus-visible:ring-cream disabled:opacity-40"
      >
        {busy && !draft.trim() ? 'Interrumpir' : 'Enviar'}
      </button>
    </form>
  )
}
