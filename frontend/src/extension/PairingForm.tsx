/** Donde se pega el código que empareja la extensión con la Nova de la Mac. Solo existe en la extensión. */

import { useEffect, useState, type FormEvent } from 'react'
import { PAIRING_KEY } from '@/extension/pairing'

// Lo que genera la Mac: 32 caracteres de base64 para URL.
const CODE_PATTERN = /^[A-Za-z0-9_-]{32}$/

/**
 * Guarda el código de emparejamiento; el service worker se vuelve a conectar con él solo.
 *
 * @returns Un desplegable con el estado y el campo para pegar el código.
 */
export function PairingForm() {
  const [paired, setPaired] = useState(false)
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)

  // Al abrir el panel, revisa si ya hay un código guardado. Nunca lo muestra.
  useEffect(() => {
    void chrome.storage.local.get(PAIRING_KEY).then((stored) => setPaired(Boolean(stored[PAIRING_KEY])))
  }, [])

  // Valida el formato y guarda el código; el service worker lo detecta y se reconecta.
  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const cleaned = code.trim()
    if (!CODE_PATTERN.test(cleaned)) {
      setError('Ese no parece el código de la Mac. Cópialo otra vez desde la barra de menú de Nova.')
      return
    }
    await chrome.storage.local.set({ [PAIRING_KEY]: cleaned })
    setCode('')
    setError(null)
    setPaired(true)
  }

  return (
    <details className="mb-2 text-sm text-muted">
      <summary className="cursor-pointer outline-none focus-visible:text-cream">
        {paired ? 'Emparejada con la Nova de la Mac' : 'Emparejar con la Nova de la Mac'}
      </summary>
      <form onSubmit={(event) => void save(event)} className="mt-2 flex flex-col gap-2">
        <label className="flex flex-col gap-1">
          En la Mac, abre el menú de Nova en la barra de arriba y elige «Copiar código para Chrome». Pégalo aquí:
          <input
            type="password"
            autoComplete="off"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            className="rounded-lg border border-line bg-night px-3 py-2 text-base text-cream outline-none focus-visible:border-glow"
          />
        </label>
        {error && (
          <p role="alert" className="text-alert">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={!code}
          className="self-start rounded-full border border-glow px-4 py-1 font-pixel text-cream outline-none hover:bg-line focus-visible:bg-line disabled:opacity-50"
        >
          Guardar
        </button>
      </form>
    </details>
  )
}
