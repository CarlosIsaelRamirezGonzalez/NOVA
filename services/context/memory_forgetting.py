"""Olvidar de verdad: Claude interpreta qué quiero olvidar, y se borra el recuerdo y lo que lo menciona."""

import asyncio

from services.agents.llms_service import LLMService
from services.context.memory_store import MemoryStore
from services.context.search_index import SearchIndex
from services.schemas import ChatMessage, ChatRequest, ForgetDecision, Memory

# Es rápido y barato, y extrae en segundo plano para no retrasar la respuesta.
EXTRACTION_MODEL = "claude-haiku-5-5"
# Una palabra corta podría borrar mensajes que no tienen nada que ver.
MIN_FORGET_TERM_CHARS = 4
FORGET_CANDIDATES = 60
FORGET_CONTEXT_MESSAGES = 6
FORGET_PROMPT = """
Carlos asked Nova to forget something. Using his message and the recent conversation, decide exactly
what he means, including vague requests like "olvida eso", which refer to what was just discussed.

Return:
- memory_ids: the ids of the memories, from the list given, that he wants gone. Be precise: don't
  include memories on other subjects. Return an empty list if nothing matches.
- search_terms: very specific words that identify the subject, such as a person's or pet's name, used
  to erase the messages that mention it. Never include common words or his own name.
"""
FORGET_SCHEMA = ForgetDecision.model_json_schema()


class MemoryEraser:
    """Decide qué borrar según lo que pedí y lo borra de la base, del índice y de la plática."""

    def __init__(self, store: MemoryStore, index: SearchIndex, llm: LLMService) -> None:
        """Guarda sus dependencias.

        Args:
            store: Base de datos, la fuente de la verdad.
            index: Índice para buscar por significado.
            llm: Cliente de Claude, que interpreta lo que quiero olvidar.
        """
        self.store = store
        self.index = index
        self.llm = llm

    async def decide(self, user_input: str) -> ForgetDecision:
        """Le pide a Claude que interprete qué quiero olvidar.

        Args:
            user_input: Mensaje con el que lo pedí. Ejemplo: `"Olvida lo que te conté de Mia."`.

        Returns:
            Los recuerdos y las palabras que hay que borrar.
        """
        completion = await self.llm.complete(self._forget_request(user_input))
        return ForgetDecision.model_validate_json(completion)

    async def erase(self, memory_ids: list[int], search_terms: list[str]) -> list[Memory]:
        """Borra recuerdos, sus vectores y los mensajes que los mencionan.

        Args:
            memory_ids: Recuerdos que se van a borrar. Ejemplo: `[12, 57]`.
            search_terms: Palabras específicas de los mensajes que se van a borrar. Ejemplo:
                `["Mia"]`.

        Returns:
            Los recuerdos borrados.
        """
        forgotten = self.store.delete_memories(memory_ids)
        for memory in forgotten:
            await asyncio.to_thread(self.index.remove, memory.id)

        erased_messages = 0
        for term in search_terms:
            if len(term.strip()) >= MIN_FORGET_TERM_CHARS:
                erased_messages += self.store.delete_messages_containing(term.strip())

        print(
            f"[Memory] forgot {len(forgotten)} memories, "
            f"erased {erased_messages} messages by term",
            flush=True,
        )
        return forgotten

    def _forget_request(self, user_input: str) -> ChatRequest:
        """Construye la petición para interpretar qué hay que olvidar.

        Args:
            user_input: Mensaje con el que lo pedí. Ejemplo: `"Olvida lo que te conté de Mia."`.

        Returns:
            La petición lista para enviarse.
        """
        memories = self.store.active_memories()[-FORGET_CANDIDATES:]
        listed = "\n".join(f"[{memory.id}] {memory.content}" for memory in memories)
        recent = self.store.recent_messages(FORGET_CONTEXT_MESSAGES)
        conversation = "\n".join(f"{item.role}: {item.content}" for item in recent)
        content = (
            f"Memories:\n{listed or '(none)'}\n\nRecent conversation:\n{conversation}\n\n"
            f"Carlos's request:\n{user_input}"
        )
        return ChatRequest(
            purpose="memory",
            model=EXTRACTION_MODEL,
            messages=[
                ChatMessage(role="system", content=FORGET_PROMPT),
                ChatMessage(role="user", content=content),
            ],
            output_schema=FORGET_SCHEMA,
        )
