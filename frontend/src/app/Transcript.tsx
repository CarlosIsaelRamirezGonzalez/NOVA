/** El historial del chat: lo que digo, lo que responde Nova, sus búsquedas, el navegador y las fotos. */

import type { Ref } from 'react'
import type { Message } from '@/chat/messages'
import { stripMarkup } from '@/app/display'

/**
 * Muestra en el chat qué buscó Nova y de dónde salió la información.
 *
 * @param props - Lo que buscó y los enlaces encontrados; sin enlaces si sigue buscando o falló.
 * @returns La nota de la búsqueda.
 */
function SearchNote({ query, sources = [] }: { query: string; sources?: string[] }) {
  return (
    <p className="text-sm text-muted">
      Buscó en internet: {query}
      {sources.map((url) => (
        <a
          key={url}
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="ml-2 underline outline-none hover:text-cream focus-visible:text-cream"
        >
          {new URL(url).hostname.replace(/^www\./, '')}
        </a>
      ))}
    </p>
  )
}

/**
 * Muestra un mensaje del chat según quién lo dijo o qué es.
 *
 * @param props - El mensaje.
 * @returns El mensaje listo para el chat.
 */
function ChatMessage({ message }: { message: Message }) {
  if (message.role === 'search') return <SearchNote query={message.text} sources={message.sources} />
  if (message.role === 'browse') return <p className="text-sm text-muted">Usó tu navegador: {message.text}</p>
  if (message.role === 'photo') {
    return (
      <img
        src={message.text}
        alt="Foto que tomó Nova con tu cámara"
        className="ml-auto w-40 -scale-x-100 rounded-lg border border-line"
      />
    )
  }
  return (
    <p
      className={
        message.role === 'user'
          ? 'ml-auto w-fit max-w-[85%] rounded-2xl bg-panel px-4 py-2 whitespace-pre-wrap text-muted'
          : 'max-w-[92%] text-lg leading-relaxed whitespace-pre-wrap'
      }
    >
      {message.role === 'nova' ? stripMarkup(message.text) : message.text}
    </p>
  )
}

/** Propiedades de {@link Transcript}. */
type Props = { messages: Message[]; interim: string; ref: Ref<HTMLDivElement> }

/**
 * El historial del chat, con lo que voy dictando al final.
 *
 * @param props - Los mensajes, lo que voy diciendo antes de enviarse y la referencia para desplazarlo.
 * @returns La lista que se desplaza.
 */
export function Transcript({ messages, interim, ref }: Props) {
  return (
    <div ref={ref} aria-live="polite" className="my-4 min-h-0 flex-1 space-y-4 overflow-y-auto">
      {/* El usuario se alinea a la derecha; Nova ocupa el ancho de lectura */}
      {/* Se omite el texto vacío: una respuesta puede empezar con solo una etiqueta */}
      {messages
        .filter((message) => message.role !== 'nova' || stripMarkup(message.text))
        .map((message) => (
          <ChatMessage key={message.id} message={message} />
        ))}

      {/* Lo que va diciendo; se oculta a lectores de pantalla para no leer cada palabra parcial */}
      {interim && (
        <p
          aria-hidden
          className="ml-auto w-fit max-w-[85%] rounded-2xl border border-dashed border-line px-4 py-2 whitespace-pre-wrap text-muted"
        >
          {interim}
        </p>
      )}
    </div>
  )
}
