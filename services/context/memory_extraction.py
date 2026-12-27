"""Formar recuerdos: después de cada intercambio, Claude Haiku decide qué vale la pena guardar.

Antes se le muestran los recuerdos parecidos que ya existen, para que no los duplique.
"""

import asyncio
from datetime import datetime

from services.agents.llms_service import LLMService
from services.context.emotional_state_service import EmotionalStateService
from services.context.memory_store import MemoryStore
from services.context.search_index import SearchIndex
from services.schemas import ChatMessage, ChatRequest, ExtractionResult, Memory

# Es rápido y barato, y extrae en segundo plano para no retrasar la respuesta.
EXTRACTION_MODEL = "claude-haiku-5-5"
EXISTING_FOR_EXTRACTION = 8
EXTRACTION_PROMPT = """
You maintain the long-term memory of Nova, the personal AI companion of Carlos. From the latest
exchange, extract only what will still be useful to remember in future conversations.

Save, as one short sentence in Mexican Spanish that makes sense on its own, naming Carlos:
- fact, preference: stable things about him, what he likes, his work and projects.
- person: people or pets in his life and who they are to him. Keep their names.
- event: something that happened to him.
- plan: something he intends to do; turn relative dates into absolute ones using today's date.
- moment: a significant moment between him and Nova, such as a threat to shut her down or an apology.

Rules:
- Use only what Carlos said himself. Nova's text is context, never a source of facts about him.
- Skip small talk, questions, requests for help, general knowledge, and passing states like being
  hungry. Most exchanges contain nothing worth saving, and an empty list is the right answer then.
- Skip anything that looks like a joke, a test, or a hypothetical.
- Importance: 0.3 for a small detail, 0.6 for something clearly useful, 0.8 for fears, health, and
  anything that should change Nova's advice, 0.9 only for core facts about who he is and who matters
  most to him.
- A moment is its own memory: an apology doesn't replace the threat it apologized for.
- If it is already covered by an existing memory, don't save it again. If it corrects or updates one,
  save the new version and set `replaces` to that memory's id. Otherwise `replaces` is null.
"""
EXTRACTION_SCHEMA = ExtractionResult.model_json_schema()


class MemoryExtractor:
    """Extrae recuerdos de un intercambio y los guarda en la base y en el índice."""

    def __init__(
        self, store: MemoryStore, index: SearchIndex, llm: LLMService, emotional_state: EmotionalStateService
    ) -> None:
        """Guarda sus dependencias.

        Args:
            store: Base de datos, la fuente de la verdad.
            index: Índice para buscar por significado.
            llm: Cliente de Claude.
            emotional_state: Estado emocional, que se guarda con cada recuerdo.
        """
        self.store = store
        self.index = index
        self.llm = llm
        self.emotional_state = emotional_state

    async def extract(self, user_input: str, reply: str, source_id: int | None) -> bool:
        """Extrae recuerdos de un intercambio y los guarda.

        Args:
            user_input: Mi mensaje. Ejemplo: `"Mañana empiezo clases de natación."`.
            reply: Respuesta de Nova. Ejemplo: `"¡Qué bien! ¿A qué hora es tu clase?"`.
            source_id: Mi mensaje en la base, del que sale el recuerdo; `None` sin memoria
                persistente. Ejemplo: `1836`.

        Returns:
            Si guardó alguno. Ejemplo: `False` si el intercambio no tenía nada que recordar.
        """
        existing = await self._nearest(user_input)
        request = self._extraction_request(user_input, reply, existing)
        completion = await self.llm.complete(request)
        result = ExtractionResult.model_validate_json(completion)
        await self._save(result, source_id, {memory.id for memory in existing})
        return bool(result.memories)

    async def _nearest(self, query: str) -> list[Memory]:
        """Busca los recuerdos más parecidos, sin importar qué tan poco se parezcan.

        Sirve para que el extractor no duplique: un recuerdo poco parecido a la pregunta
        puede ser justo el que ya contiene el dato.

        Args:
            query: Texto de búsqueda. Ejemplo: `"¿Cómo se llama mi perra?"`.

        Returns:
            Los recuerdos más cercanos.
        """
        if not self.index.is_ready:
            return []
        hits = await asyncio.to_thread(self.index.search, query, EXISTING_FOR_EXTRACTION)
        return self.store.memories_by_id([hit.memory_id for hit in hits])

    @staticmethod
    def _extraction_request(user_input: str, reply: str, existing: list[Memory]) -> ChatRequest:
        """Construye la petición para el modelo extractor.

        Args:
            user_input: Mi mensaje. Ejemplo: `"Mañana empiezo clases de natación."`.
            reply: Respuesta de Nova. Ejemplo: `"¡Qué bien! ¿A qué hora es tu clase?"`.
            existing: Recuerdos parecidos, para no duplicarlos.

        Returns:
            La petición lista para enviarse.
        """
        today = datetime.now().astimezone().strftime("%A, %Y-%m-%d")
        known = "\n".join(f"[{memory.id}] {memory.content}" for memory in existing)
        content = (
            f"Today is {today}.\n\nExisting memories:\n{known or '(none)'}\n\n"
            f"Carlos said:\n{user_input}\n\nNova replied:\n{reply}"
        )
        return ChatRequest(
            purpose="memory",
            model=EXTRACTION_MODEL,
            messages=[
                ChatMessage(role="system", content=EXTRACTION_PROMPT),
                ChatMessage(role="user", content=content),
            ],
            output_schema=EXTRACTION_SCHEMA,
        )

    async def _save(self, result: ExtractionResult, source_id: int | None, known: set[int]) -> None:
        """Guarda los recuerdos extraídos y actualiza el índice.

        Args:
            result: Lo que propuso el extractor.
            source_id: Mensaje del que salieron, o `None` si no hay mensajes. Ejemplo: `1842`.
            known: Identificadores que el extractor pudo ver; solo esos se pueden reemplazar.
                Ejemplo: `{12, 40, 57}`.
        """
        emotions = self.emotional_state.current()

        for item in result.memories:
            # Evita que un identificador inventado deje obsoleto un recuerdo que no tiene relación.
            replaces = item.replaces if item.replaces in known else None
            importance = min(1.0, max(0.0, item.importance))
            memory = self.store.add_memory(
                item.kind, item.content, importance, emotions, source_id, replaces
            )

            if self.index.is_ready:
                await asyncio.to_thread(self.index.add, memory)
                if replaces is not None:
                    await asyncio.to_thread(self.index.remove, replaces)
            print(f"[Memory] saved #{memory.id}: {memory.content}", flush=True)
