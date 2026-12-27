/** El WebSocket con el servidor: abrirlo, autenticarse, reconectarse y mandar mensajes. */

import type { ClientMessage, ServerEvent } from '@/connection/protocol'
import { IS_EXTENSION, readToken, saveToken, socketUrl } from '@/connection/server'

const RECONNECT_MS = 1500
// El servidor web cierra con este código si la sesión venció: hay que volver a pedir la contraseña.
const UNAUTHORIZED_CLOSE_CODE = 4401

/** Responde por el mismo WebSocket por el que llegó la petición. */
export type Reply = (message: ClientMessage) => void

/** Lo que la conexión avisa a quien la usa. */
export type ConnectionHandlers = {
  /** Se abrió el WebSocket, la primera vez o tras reconectarse. */
  onOpen: () => void
  /** Llegó el audio de una frase. */
  onAudio: (bytes: ArrayBuffer) => void
  /** Llegó un evento; `reply` contesta por el mismo WebSocket, aunque luego se reconecte. */
  onEvent: (event: ServerEvent, reply: Reply) => void
  /** Se perdió la conexión; se reintenta sola. */
  onClose: () => void
}

/** Mantiene un WebSocket abierto con el servidor de Nova y lo reabre si se cae. */
export class NovaConnection {
  private socket: WebSocket | null = null
  private retry: ReturnType<typeof setTimeout> | undefined
  private disposed = false
  private readonly handlers: ConnectionHandlers

  /**
   * Prepara la conexión sin abrirla todavía.
   *
   * @param handlers - Quién recibe la apertura, el audio, los eventos y el cierre.
   */
  constructor(handlers: ConnectionHandlers) {
    this.handlers = handlers
  }

  /** Si se puede mandar algo ahora mismo. */
  get isOpen(): boolean {
    return this.socket?.readyState === WebSocket.OPEN
  }

  /** Abre la conexión. */
  start(): void {
    const ws = new WebSocket(socketUrl())
    ws.binaryType = 'arraybuffer'
    this.socket = ws
    // Responde por este mismo WebSocket, aunque luego se abra otro.
    const reply: Reply = (message) => {
      if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(message))
    }

    ws.onopen = () => {
      // La extensión no tiene la cookie: su sesión va en el primer mensaje.
      if (IS_EXTENSION) reply({ type: 'auth', token: readToken() ?? '' })
      this.handlers.onOpen()
    }

    // El binario es audio; el texto es un evento JSON.
    ws.onmessage = ({ data }) => {
      if (data instanceof ArrayBuffer) {
        this.handlers.onAudio(data)
        return
      }
      this.handlers.onEvent(JSON.parse(data) as ServerEvent, reply)
    }

    ws.onclose = ({ code }) => {
      if (this.disposed) return
      this.handlers.onClose()
      // Sin sesión, reconectar no sirve: al recargar aparece la pantalla de acceso.
      if (code === UNAUTHORIZED_CLOSE_CODE) {
        if (IS_EXTENSION) saveToken(null)
        location.reload()
        return
      }
      this.retry = setTimeout(() => this.start(), RECONNECT_MS)
    }
  }

  /**
   * Manda un mensaje si la conexión está abierta.
   *
   * @param message - Lo que se manda.
   * @returns Si se pudo mandar.
   */
  send(message: ClientMessage): boolean {
    if (!this.isOpen) return false
    this.socket!.send(JSON.stringify(message))
    return true
  }

  /** Cierra la conexión para siempre, sin reintentar ni avisar. */
  dispose(): void {
    this.disposed = true
    clearTimeout(this.retry)
    this.socket?.close()
  }
}
