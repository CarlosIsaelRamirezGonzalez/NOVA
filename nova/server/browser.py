"""Usar Chrome: mandar acciones a la extensión y esperar lo que pasó.

Chrome llega por dos caminos: el panel de la extensión, que es una pantalla más, o el puente que
abre el service worker para prestarle el navegador a la Nova de la Mac.
"""

from collections.abc import AsyncIterator

from pydantic import TypeAdapter, ValidationError

from nova.server.replies import PendingReplies
from nova.server.screens import ClientSocket, send
from nova.server.texts import BROWSER_NO_RESPONSE
from services.schemas import BrowserAction, BrowserActionEvent, BrowserResultRequest

# Incluye el tiempo que tarde en confirmar una compra o un envío en la extensión.
BROWSER_ACTION_TIMEOUT_SECONDS = 90
BROWSER_RESULT = TypeAdapter(BrowserResultRequest)


class BrowserRemote:
    """Manda acciones al navegador y recibe sus resultados."""

    def __init__(self) -> None:
        """Empieza sin Chrome conectado."""
        self.replies: PendingReplies[BrowserResultRequest] = PendingReplies()
        # Chrome conectado por el service worker: así la Nova de la Mac también usa el navegador.
        self.bridge: ClientSocket | None = None

    def lent(self) -> ClientSocket | None:
        """Busca el navegador que prestó Chrome a la Mac.

        Returns:
            Su conexión, o `None` si Chrome no está conectado.
        """
        return self.bridge if self.bridge and not self.bridge.closed else None

    async def act(self, socket: ClientSocket, action: BrowserAction) -> BrowserResultRequest:
        """Pide una acción en el navegador y espera lo que pasó.

        Args:
            socket: Conexión con la extensión: su panel o su puente.
            action: Qué hacer.

        Returns:
            Lo que respondió la extensión, o un fallo si no respondió a tiempo.
        """
        request_id = self.replies.new_id()
        event = BrowserActionEvent(request_id=request_id, action=action)
        try:
            return await self.replies.ask(
                request_id, lambda: send(socket, event), BROWSER_ACTION_TIMEOUT_SECONDS
            )
        except (TimeoutError, ConnectionError):
            return BrowserResultRequest(request_id=request_id, ok=False, text=BROWSER_NO_RESPONSE)

    def resolve(self, result: BrowserResultRequest) -> None:
        """Entrega al turno en espera lo que hizo la extensión.

        Args:
            result: Respuesta de la extensión; se ignora si nadie la espera.
        """
        self.replies.resolve(result.request_id, result)

    async def lend(self, socket: ClientSocket, messages: AsyncIterator[str]) -> None:
        """Atiende el puente con el que Chrome le presta el navegador a la Mac, hasta que se cierra.

        Por aquí solo viajan acciones del navegador y sus resultados: ni la plática, ni la memoria,
        ni el audio.

        Args:
            socket: Conexión del service worker de la extensión.
            messages: Texto de cada mensaje que llega por ella.
        """
        self.bridge = socket
        print("[Browser] Chrome connected", flush=True)
        try:
            async for data in messages:
                # Lo único que se espera son resultados; el resto (como el pulso) se ignora.
                try:
                    self.resolve(BROWSER_RESULT.validate_json(data))
                except ValidationError:
                    continue
        finally:
            if self.bridge is socket:
                self.bridge = None
                print("[Browser] Chrome disconnected", flush=True)
