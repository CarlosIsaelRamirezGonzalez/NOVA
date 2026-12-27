"""Una respuesta de Claude en streaming: separa emociones y herramientas, y reparte texto y voz.

Mientras llega el texto, el nombre de muletilla se quita, las etiquetas de emoción se convierten en
el ánimo de Nova, el texto limpio va a la pantalla y cada oración completa va a la voz. Si Claude
pide una herramienta, la respuesta se corta ahí para no pagar por lo que escribiría sin el resultado.
"""

from collections.abc import Callable
from contextlib import aclosing

from services.agents.llms_service import LLMService
from services.agents.turn.channel import TurnChannel
from services.agents.turn.speech import SpeechPipeline
from services.agents.turn.tools import ToolPermissions
from services.chunk.chunk_service import ChunkingService
from services.chunk.emotion_filter import EmotionTagFilter
from services.chunk.name_filter import NameFilter
from services.context.emotional_state_service import EmotionalStateService
from services.schemas import ChatRequest, FilteredText, StreamedReply


class ReplyStreamer:
    """Hace una llamada a Claude y entrega lo que va llegando."""

    def __init__(self, llm: LLMService, emotional_state: EmotionalStateService) -> None:
        """Prepara las llamadas.

        Args:
            llm: Cliente de Claude.
            emotional_state: Ánimo de Nova; cada etiqueta de emoción lo mueve.
        """
        self.llm = llm
        self.emotional_state = emotional_state

    async def stream(
        self,
        request: ChatRequest,
        speech: SpeechPipeline,
        channel: TurnChannel,
        on_text: Callable[[str], None],
        tools: ToolPermissions | None = None,
    ) -> StreamedReply:
        """Hace la llamada y reparte la respuesta conforme llega.

        Args:
            request: Petición para Claude.
            speech: Voz del turno.
            channel: Pantalla del turno.
            on_text: Recibe el texto crudo que va llegando, para guardarlo si interrumpo.
            tools: Herramientas delicadas que se aceptan; `None` si ya no se puede pedir ninguna,
                como en la respuesta que sigue a una herramienta.

        Returns:
            La respuesta completa y la herramienta que pidió, si pidió alguna.
        """
        chunking = ChunkingService()
        emotion_filter = EmotionTagFilter()
        name_filter = NameFilter()
        reply = StreamedReply()

        async def take(text: str) -> FilteredText:
            """Registra texto ya sin la muletilla y lo manda limpio a la pantalla y a la voz.

            Args:
                text: Lo que llegó, sin la muletilla. Ejemplo: `"Listo [[sa"`.

            Returns:
                Lo que traía, ya separado: texto, emociones y herramientas.
            """
            reply.raw_text += text
            on_text(text)
            filtered = emotion_filter.feed(text)
            for blend in filtered.blends:
                await channel.emotion(self.emotional_state.absorb(blend))
            await _forward_text(filtered.text, chunking, speech, channel)
            return filtered

        # `aclosing` cierra la conexión aunque se corte el stream antes de que termine.
        async with aclosing(self.llm.stream_response(request)) as tokens:
            async for raw_token in tokens:
                # Mi nombre como muletilla se quita aquí: ni se oye, ni se ve, ni queda en el historial.
                token = name_filter.feed(raw_token)
                if not token:
                    continue
                filtered = await take(token)
                if tools is not None and _takes_tool(reply, filtered, tools):
                    break

        # Lo que retuvo el filtro del nombre sigue el mismo camino que el resto.
        rest = name_filter.flush()
        if rest:
            await take(rest)

        # Libera el texto retenido y la última frase, que puede no tener puntuación.
        await _forward_text(emotion_filter.flush(), chunking, speech, channel)
        final_chunk = chunking.flush()
        if final_chunk:
            speech.enqueue(final_chunk)
        return reply


def _takes_tool(reply: StreamedReply, filtered: FilteredText, tools: ToolPermissions) -> bool:
    """Anota la herramienta que pidió Claude, si se acepta, y dice si hay que cortar la respuesta.

    Moverse no corta: se mueve y sigue hablando.

    Args:
        reply: Respuesta en curso; aquí se anota la herramienta.
        filtered: Lo último que llegó, ya separado.
        tools: Herramientas delicadas que se aceptan.

    Returns:
        Si hay que dejar de leer la respuesta. Ejemplo: `True` si pidió buscar en internet.
    """
    if filtered.photo_requested:
        reply.photo_requested = True
        return True
    if filtered.forget_requested:
        reply.forget_requested = True
        return True
    reply.move_place = reply.move_place or filtered.move_place
    if filtered.search_query:
        reply.search_query = filtered.search_query
        return True
    if filtered.learn_face_requested and tools.learn_face:
        reply.learn_face_requested = True
        return True
    if filtered.email_request and tools.email:
        reply.email_request = filtered.email_request
        return True
    if filtered.write_instructions and tools.write:
        reply.write_instructions = filtered.write_instructions
        return True
    if filtered.browse_task and tools.browse:
        reply.browse_task = filtered.browse_task
        return True
    return False


async def _forward_text(text: str, chunking: ChunkingService, speech: SpeechPipeline, channel: TurnChannel) -> None:
    """Envía texto limpio a la pantalla y sus frases completas a la voz.

    Args:
        text: Texto ya sin etiquetas. Ejemplo: `"¡Claro que sí! "`.
        chunking:
 Acumulador de frases de la llamada.
        speech: Voz del turno.
        channel: Pantalla del turno.
    """
    if not text:
        return
    await channel.token(text)
    for chunk in chunking.add_token(text):
        speech.enqueue(chunk)
