"""Pedirle algo a una pantalla y esperar su respuesta, como una foto o una acción en el navegador.

La respuesta llega después, por el mismo WebSocket que trae todo lo demás. Cada petición lleva un
identificador para reconocer la suya entre lo que llegue.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable


class PendingReplies[T]:
    """Peticiones a la interfaz que esperan respuesta, cada una con su identificador."""

    def __init__(self) -> None:
        """Empieza sin peticiones pendientes."""
        self.waiting: dict[str, asyncio.Future[T]] = {}

    @staticmethod
    def new_id() -> str:
        """Crea un identificador para una petición.

        Returns:
            Un identificador que no se repite.
        """
        return uuid.uuid4().hex

    async def ask(self, request_id: str, send: Callable[[], Awaitable[None]], timeout: float) -> T:
        """Manda una petición y espera la respuesta que traiga su identificador.

        Args:
            request_id: Identificador de esta petición, ya incluido en lo que se manda.
            send: Manda la petición a la pantalla.
            timeout: Cuántos segundos esperar la respuesta.

        Returns:
            La respuesta.

        Raises:
            TimeoutError: Si no respondió a tiempo.
        """
        pending: asyncio.Future[T] = asyncio.get_running_loop().create_future()
        self.waiting[request_id] = pending
        try:
            await send()
            return await asyncio.wait_for(pending, timeout)
        finally:
            self.waiting.pop(request_id, None)

    def resolve(self, request_id: str, value: T) -> None:
        """Entrega una respuesta a la petición que la espera.

        Args:
            request_id: Identificador que trae la respuesta.
            value: La respuesta; se ignora si nadie la espera, por ejemplo si ya venció.
        """
        pending = self.waiting.get(request_id)
        if pending and not pending.done():
            pending.set_result(value)
