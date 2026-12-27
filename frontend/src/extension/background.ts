/**
 * Service worker de la extensión de Nova.
 *
 * Abre el panel lateral al tocar el icono y le presta el navegador a la Nova de la Mac: se
 * conecta al servidor local (`127.0.0.1:8787/browser`) y ejecuta las acciones que le pida, aunque
 * el panel esté cerrado. Si la Mac no tiene a Nova abierta, lo vuelve a intentar cada minuto.
 *
 * Solo obedece a la Mac emparejada: cada lado firma un número al azar del otro con el código que
 * pegaste en el panel. Otro programa que tome el puerto 8787 no conoce el código y no puede mandar nada.
 */

import { runBrowserAction, type BrowserAction } from '@/browser/actions'
import { PAIRING_KEY } from '@/extension/pairing'

const MAC_SERVER = 'ws://127.0.0.1:8787/browser'
const RECONNECT_ALARM = 'nova-mac-reconnect'
// Chrome duerme al service worker tras 30 s sin actividad; un pulso lo mantiene despierto.
const KEEPALIVE_MS = 20000
const CONFIRM_WIDTH = 420
const CONFIRM_HEIGHT = 220

/** Pedido de acción que manda la Mac; mismo formato que en el panel. */
type BrowserActionEvent = { type: 'browser_action'; request_id: string; action: BrowserAction }

/** Saludo de la Mac: su número al azar y la firma del nuestro. */
type BridgeHello = { type: 'hello'; nonce: string; proof?: string | null }

/** Respuesta de la ventanita de confirmación. */
type ConfirmAnswer = { type: 'nova-confirm'; id: string; accepted: boolean }

let socket: WebSocket | null = null
let keepalive: ReturnType<typeof setInterval> | undefined
// Confirmaciones abiertas: la ventanita de cada una y cómo avisar la respuesta.
const pendingConfirmations = new Map<string, { windowId?: number; resolve: (accepted: boolean) => void }>()

// Al tocar el icono se abre el panel lateral.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch((error: unknown) => {
  console.error('[Nova] No se pudo configurar el panel lateral', error)
})

/**
 * Pregunta a Carlos en una ventanita, porque el panel puede estar cerrado.
 *
 * @param question - Lo que Nova quiere hacer.
 * @returns Si dijo que sí; cerrar la ventana cuenta como no.
 */
async function confirmInWindow(question: string): Promise<boolean> {
  const id = crypto.randomUUID()
  const url = chrome.runtime.getURL(`confirm.html?id=${id}&q=${encodeURIComponent(question)}`)
  return new Promise<boolean>((resolve) => {
    pendingConfirmations.set(id, { resolve })
    void chrome.windows
      .create({ url, type: 'popup', width: CONFIRM_WIDTH, height: CONFIRM_HEIGHT, focused: true })
      .then((created) => {
        const pending = pendingConfirmations.get(id)
        if (pending) pending.windowId = created?.id
      })
  })
}

/**
 * Entrega la respuesta de una confirmación y la olvida.
 *
 * @param id - Confirmación.
 * @param accepted - Si dijo que sí.
 */
function settleConfirmation(id: string, accepted: boolean): void {
  const pending = pendingConfirmations.get(id)
  if (!pending) return
  pendingConfirmations.delete(id)
  pending.resolve(accepted)
}

chrome.runtime.onMessage.addListener((message: ConfirmAnswer) => {
  if (message?.type === 'nova-confirm') settleConfirmation(message.id, message.accepted)
})

chrome.windows.onRemoved.addListener((windowId) => {
  for (const [id, pending] of pendingConfirmations) {
    if (pending.windowId === windowId) settleConfirmation(id, false)
  }
})

/**
 * Firma un número con el código de emparejamiento, igual que `sign` en `nova/server/bridge_pairing.py`.
 *
 * @param code - Código de emparejamiento.
 * @param side - Quién firma: `server` o `extension`.
 * @param nonce - Número al azar del otro lado.
 * @returns La firma HMAC-SHA256 en hexadecimal.
 */
async function sign(code: string, side: string, nonce: string): Promise<string> {
  const encoder = new TextEncoder()
  const key = await crypto.subtle.importKey('raw', encoder.encode(code), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign'])
  const signature = await crypto.subtle.sign('HMAC', key, encoder.encode(`${side}:${nonce}`))
  return [...new Uint8Array(signature)].map((byte) => byte.toString(16).padStart(2, '0')).join('')
}

/**
 * Crea un número al azar para que la Mac lo firme.
 *
 * @returns 16 bytes en hexadecimal.
 */
function newNonce(): string {
  return [...crypto.getRandomValues(new Uint8Array(16))].map((byte) => byte.toString(16).padStart(2, '0')).join('')
}

/**
 * Lee el código de emparejamiento que se pegó en el panel.
 *
 * @returns El código, o `null` si todavía no se emparejó.
 */
async function pairingCode(): Promise<string | null> {
  const stored = await chrome.storage.local.get(PAIRING_KEY)
  const code = stored[PAIRING_KEY]
  return typeof code === 'string' && code ? code : null
}

/**
 * Ejecuta una acción que pidió la Mac ya verificada y le contesta.
 *
 * @param ws - Conexión con la Mac.
 * @param event - La acción pedida.
 */
function answerAction(ws: WebSocket, event: BrowserActionEvent): void {
  void runBrowserAction(event.action, confirmInWindow).then((result) => {
    if (ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'browser_result', request_id: event.request_id, ...result }))
    }
  })
}

/** Se conecta a la Nova de la Mac, si no lo está ya y si ya se emparejó. */
async function connect(): Promise<void> {
  if (socket && socket.readyState <= WebSocket.OPEN) return
  const code = await pairingCode()
  if (!code || (socket && socket.readyState <= WebSocket.OPEN)) return
  const ws = new WebSocket(MAC_SERVER)
  socket = ws
  const ownNonce = newNonce()
  // Hasta que la Mac firme bien nuestro número, no se obedece nada de lo que mande.
  let verified = false

  ws.onopen = () => {
    ws.send(JSON.stringify({ type: 'hello', nonce: ownNonce }))
    clearInterval(keepalive)
    keepalive = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'ping' }))
    }, KEEPALIVE_MS)
  }

  ws.onmessage = async ({ data }) => {
    const event = JSON.parse(String(data)) as BrowserActionEvent | BridgeHello
    if (!verified) {
      // El primer mensaje debe ser el saludo firmado; cualquier otra cosa cierra la conexión.
      const isMac = event.type === 'hello' && event.proof === (await sign(code, 'server', ownNonce))
      if (!isMac) return ws.close()
      verified = true
      ws.send(JSON.stringify({ type: 'proof', proof: await sign(code, 'extension', event.nonce) }))
      return
    }
    if (event.type === 'browser_action') answerAction(ws, event)
  }

  // Sin la Mac, no se insiste aquí: la alarma lo vuelve a intentar cada minuto.
  ws.onclose = () => {
    clearInterval(keepalive)
    if (socket === ws) socket = null
  }
}

// Chrome puede dormir al service worker; la alarma lo despierta para reconectarse.
chrome.alarms.create(RECONNECT_ALARM, { periodInMinutes: 1 })
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === RECONNECT_ALARM) void connect()
})
chrome.runtime.onStartup.addListener(() => void connect())
chrome.runtime.onInstalled.addListener(() => void connect())
// Al pegar un código nuevo en el panel, se vuelve a conectar con él.
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'local' || !(PAIRING_KEY in changes)) return
  socket?.close()
  socket = null
  void connect()
})
void connect()
