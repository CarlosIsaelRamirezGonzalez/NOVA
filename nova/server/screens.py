"""Las pantallas conectadas: mandarle un evento a una o a todas, y el chat que se les muestra."""

from typing import Protocol

from services.agents.turn.gestures import GESTURES, gesture_message
from services.chunk.emotion_filter import strip_tags
from services.context.memory_store import MemoryStore
from services.schemas import HistoryMessage, ServerEvent

# Cuántos mensajes guardados se muestran al abrir una pantalla.
HISTORY_MESSAGES_SHOWN = 60


class ClientSocket(Protocol):
    """Conexión con una pantalla, venga de aiohttp (Mac) o de FastAPI (web)."""

    @property
    def closed(self) -> bool:
        """Indica si la conexión ya se cerró.

        Returns:
            Si ya no se le puede enviar nada. Ejemplo: `False` mientras la pantalla siga abierta.
        """
        ...

    async def send_str(self, data: str) -> None:
        """Envía un evento en JSON.

        Args:
            data: El evento. Ejemplo: `'{"type":"token","text":"Claro, "}'`.
        """
        ...

    async def send_bytes(self, data: bytes) -> None:
        """Envía un fragmento de audio.

        Args:
            data: El audio, en MP3. Ejemplo: `b"\\xff\\xf3\\xc4\\x00..."`.
        """
        ...


async def send(socket: ClientSocket, event: ServerEvent) -> None:
    """Envía un evento a una pantalla, en JSON.

    Args:
        socket: Pantalla que lo recibe.
        event: Evento que se va a enviar.
    """
    await socket.send_str(event.model_dump_json())


class Screens:
    """Las pantallas abiertas: la ventana flotante, el navegador, el panel de la extensión."""

    def __init__(self) -> None:
        """Empieza sin pantallas."""
        self.open: set[ClientSocket] = set()

    def add(self, socket: ClientSocket) -> None:
        """Registra una pantalla que se acaba de conectar.

        Args:
            socket: Pantalla nueva.
        """
        self.open.add(socket)

    def remove(self, socket: ClientSocket) -> None:
        """Olvida una pantalla que se desconectó.

        Args:
            socket: Pantalla que se fue.
        """
        self.open.discard(socket)

    def any_open(self) -> ClientSocket | None:
        """Busca una pantalla que siga abierta.

        Returns:
            Cualquiera de ellas, o `None` si no queda ninguna.
        """
        return next((socket for socket in self.open if not socket.closed), None)

    async def broadcast(self, event: ServerEvent) -> None:
        """Envía un evento a todas las pantallas abiertas.

        Una pestaña que se cerró o recargó puede seguir en la lista un momento. Eso no debe
        tumbar el turno de la pestaña con la que se está conversando.

        Args:
            event: Evento que se va a enviar.
        """
        for socket in list(self.open):
            try:
                await send(socket, event)
            except ConnectionError:
                self.open.discard(socket)


def visible_history(store: MemoryStore) -> list[HistoryMessage]:
    """Prepara la conversación guardada para mostrarla en el chat.

    Args:
        store: Memoria con los mensajes.

    Returns:
        Los mensajes visibles, del más antiguo al más reciente.
    """
    history = [
        HistoryMessage(role=item.role, text=_visible_text(item.content))
        for item in store.recent_messages(HISTORY_MESSAGES_SHOWN)
        if item.role != "system"
    ]
    return [message for message in history if message.text]


def _visible_text(content: str) -> str:
    """Prepara un mensaje guardado para mostrarlo en el chat.

    Args:
        content: Texto guardado, con etiquetas o la descripción de un gesto. Ejemplo:
            `"[[happy]] ¡Claro que sí!"`.

    Returns:
        El texto para la interfaz. Ejemplo: `"¡Claro que sí!"`, o
        `"(Le hiciste pulgar arriba)"` si era un gesto.
    """
    for gesture, _, _, label in GESTURES:
        if content == gesture_message(gesture):
            return label
    return strip_tags(content)
