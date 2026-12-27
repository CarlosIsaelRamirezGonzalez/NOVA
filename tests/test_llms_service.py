"""Pruebas de `LLMService.stream_response` con eventos de streaming como los de Anthropic."""

from types import SimpleNamespace

from services.agents.llms_service import LLMService
from services.schemas import ChatMessage, ChatRequest


def tool_start(index: int, name: str) -> SimpleNamespace:
    """Evento con el que Claude empieza a pedir una herramienta.

    Args:
        index: Posición del bloque en la respuesta. Ejemplo: `0`.
        name: Herramienta pedida. Ejemplo: `"web_search"`.

    Returns:
        El evento `content_block_start`.
    """
    block = SimpleNamespace(type="tool_use", name=name)
    return SimpleNamespace(type="content_block_start", index=index, content_block=block)


def tool_arguments(index: int, partial_json: str) -> SimpleNamespace:
    """Evento con un pedazo de los argumentos de una herramienta.

    Args:
        index: Bloque al que pertenece. Ejemplo: `1`.
        partial_json: Pedazo del JSON. Ejemplo: `'{"query": "clima'`.

    Returns:
        El evento `content_block_delta`.
    """
    delta = SimpleNamespace(type="input_json_delta", partial_json=partial_json)
    return SimpleNamespace(type="content_block_delta", index=index, delta=delta)


class FakeStream:
    """El stream de la librería de Anthropic: entrega eventos y al final el mensaje completo."""

    def __init__(self, events: list[SimpleNamespace]) -> None:
        """Guarda los eventos.

        Args:
            events: Eventos en el orden en que llegan.
        """
        self.events = events
        self.current_message_snapshot = None

    async def __aenter__(self) -> "FakeStream":
        """Abre el stream.

        Returns:
            El mismo stream.
        """
        return self

    async def __aexit__(self, *_: object) -> None:
        """Cierra el stream.

        Args:
            _: La excepción que cerró el bloque, si hubo; se ignora.
        """

    def __aiter__(self) -> "FakeStream":
        """Recorre los eventos.

        Returns:
            El mismo stream.
        """
        self.position = 0
        return self

    async def __anext__(self) -> SimpleNamespace:
        """Entrega el siguiente evento.

        Returns:
            El evento.

        Raises:
            StopAsyncIteration: Si ya no quedan.
        """
        if self.position >= len(self.events):
            raise StopAsyncIteration
        self.position += 1
        return self.events[self.position - 1]

    async def get_final_message(self) -> SimpleNamespace:
        """Entrega el mensaje completo.

        Returns:
            El mensaje, terminado porque pidió una herramienta.
        """
        return SimpleNamespace(stop_reason="tool_use", stop_details=None)


def make_service(events: list[SimpleNamespace]) -> LLMService:
    """Arma el servicio con un cliente de Anthropic falso.

    Args:
        events: Eventos que devolverá el stream.

    Returns:
        El servicio listo para pedir una respuesta.
    """
    client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **_: FakeStream(events)))
    return LLMService(client)


async def collect(service: LLMService) -> list[str]:
    """Junta todo lo que entrega una respuesta.

    Args:
        service: Servicio con el cliente falso.

    Returns:
        Los fragmentos en orden. Ejemplo: `["[[search: clima en Monterrey]]"]`.
    """
    request = ChatRequest(
        model="claude-haiku-5-5",
        messages=[
            ChatMessage(role="system", content="Eres Nova."),
            ChatMessage(role="user", content="Hola"),
        ],
    )
    return [part async for part in service.stream_response(request)]


async def test_one_tool_becomes_its_tag() -> None:
    """Una búsqueda pedida como herramienta llega como su etiqueta."""
    events = [
        tool_start(0, "web_search"),
        tool_arguments(0, '{"query": "clima'),
        tool_arguments(0, ' en Monterrey"}'),
    ]
    assert await collect(make_service(events)) == ["[[search: clima en Monterrey]]"]


async def test_two_tools_keep_only_the_first() -> None:
    """Si pide dos herramientas, se usa la primera; antes se mezclaban y no se usaba ninguna."""
    events = [
        tool_start(0, "web_search"),
        tool_arguments(0, '{"query": "clima en Monterrey"}'),
        tool_start(1, "move_on_screen"),
        tool_arguments(1, '{"place": "left"}'),
    ]
    assert await collect(make_service(events)) == ["[[search: clima en Monterrey]]"]
