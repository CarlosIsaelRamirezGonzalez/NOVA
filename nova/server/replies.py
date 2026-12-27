"""Pedirle algo a una pantalla y esperar su respuesta, como una foto o una acción en el navegador.

La respuesta llega después, por el mismo WebSocket que trae todo lo demás. Cada petición lleva un
identificador para reconocer la suya entre lo que llegue.
"""

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ConfigDict


class PendingReply(BaseModel):
    """Una petición que espera su respuesta.

    Attributes:
        request_id: Identificador que trae la respuesta.
        future: Se cumple cuando llega.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    request_id: str
    future: asyncio.Future[Any]


class PendingReplies[T]:
    """Peticiones a la interfaz que esperan respuesta, cada una con su identificador."""

    def __init__(self) -> None:
        """Empieza sin peticiones pendientes."""
        self.waiting: list[PendingReply] = []

    @staticmethod
    def new_id() -> str:
        """Crea un identificador para una petición.

        Returns:
            Un identificador que no se repite. Ejemplo: `"8882f06f0b2b491cb8b5731e1fb42f66"`.
        """
        return uuid.uuid4().hex

    async def ask(self, request_id: str, send: Callable[[], Awaitable[None]], timeout: float) -> T:
        """Manda una petición y espera la respuesta que traiga su identificador.

        Args:
            request_id: Identificador de esta petición, ya incluido en lo que se manda. Ejemplo:
                `"8882f06f0b2b491cb8b5731e1fb42f66"`.
            send: Manda la petición a la pantalla.
            timeout: Cuántos segundos esperar la respuesta. Ejemplo: `30`.

        Returns:
            La respuesta.

        Raises:
            TimeoutError: Si no respondió a tiempo.
        """
        pending = PendingReply(request_id=request_id, future=asyncio.get_running_loop().create_future())
        self.waiting.append(pending)
        try:
            await send()
            return await asyncio.wait_for(pending.future, timeout)
        finally:
            self.waiting.remove(pending)

    def resolve(self, request_id: str, value: T) -> None:
        """Entrega una respuesta a la petición que la espera.

        Args:
            request_id: Identificador que trae la respuesta. Ejemplo:
                `"8882f06f0b2b491cb8b5731e1fb42f66"`.
            value: La respuesta; se ignora si nadie la espera, por ejemplo si ya venció.
        """
        pending = next((item for item in self.waiting if item.request_id == request_id), None)
        if pending and not pending.future.done():
            pending.future.set_result(value)
