"""Recuerdos de Nova: decide qué guardar de cada conversación y qué recordar en cada turno."""

import asyncio
import time
import traceback
from collections.abc import Awaitable, Callable

from services.agents.llms_service import LLMService
from services.context.emotional_state_service import EmotionalStateService
from services.context.memory_extraction import MemoryExtractor
from services.context.memory_forgetting import MemoryEraser
from services.context.memory_store import MemoryStore
from services.context.obsidian_vault import ObsidianVault
from services.context.search_index import SearchIndex
from services.schemas import (
    BrainEvent,
    BrainLink,
    Memory,
)

RECALL_LIMIT = 6
SEARCH_CANDIDATES = 15
MIN_SIMILARITY = 0.15
# Lo que se vivió con intensidad y lo que importa más vuelve a la mente con más facilidad.
EMOTION_WEIGHT = 0.12
IMPORTANCE_WEIGHT = 0.08
# Con un límite bajo se perdían cosas útiles: buscar por significado no siempre las encuentra.
PROFILE_IMPORTANCE = 0.6
PROFILE_LIMIT = 20

# Enlaces entre recuerdos para el cerebro y Obsidian.
LINK_NEIGHBORS = 4
MIN_LINK_STRENGTH = 0.3


# Al reiniciar rápido, el proceso anterior puede tardar en soltar la carpeta del índice.
INDEX_OPEN_ATTEMPTS = 20
INDEX_RETRY_SECONDS = 1.0

SECONDS_PER_HOUR = 3600
SECONDS_PER_DAY = 86400


def describe_age(created_at: float) -> str:
    """Expresa hace cuánto se formó un recuerdo.

    Args:
        created_at: Momento en que se guardó, en segundos desde 1970. Ejemplo: `1766761200.0`.

    Returns:
        La antigüedad en inglés, para el prompt. Ejemplo: `"3 day(s) ago"`.
    """
    elapsed = time.time() - created_at
    if elapsed < SECONDS_PER_HOUR:
        return "earlier today"
    if elapsed < SECONDS_PER_DAY:
        return f"{round(elapsed / SECONDS_PER_HOUR)} hour(s) ago"
    return f"{round(elapsed / SECONDS_PER_DAY)} day(s) ago"


def describe_memory(memory: Memory) -> str:
    """Redacta un recuerdo con cuándo se formó y qué se sintió.

    Args:
        memory: Recuerdo que se va a describir.

    Returns:
        Una línea para el prompt. Ejemplo:
        `"- (3 day(s) ago; you felt happy 0.6) Su perra se llama Mia."`.
    """
    felt = ", ".join(f"{item.name} {item.intensity:.1f}" for item in memory.emotions.components)
    feeling = f"; you felt {felt}" if felt else ""
    return f"- ({describe_age(memory.created_at)}{feeling}) {memory.content}"


class MemoryService:
    """Forma recuerdos en segundo plano y recupera los relevantes en cada turno."""

    def __init__(
        self,
        store: MemoryStore,
        index: SearchIndex,
        llm: LLMService,
        emotional_state: EmotionalStateService,
    ) -> None:
        """Guarda sus dependencias.

        Args:
            store: Base de datos, la fuente de la verdad.
            index: Índice para buscar por significado.
            llm: Cliente de la API de chat.
            emotional_state: Estado emocional, que se guarda con cada recuerdo.
        """
        self.store = store
        self.index = index
        self.llm = llm
        self.emotional_state = emotional_state
        # Recordar y olvidar comparten candado: un recuerdo a medio guardar no debe escaparse.
        self.lock = asyncio.Lock()
        self.extractor = MemoryExtractor(store, index, llm, emotional_state)
        self.eraser = MemoryEraser(store, index, llm)
        self.pending: set[asyncio.Task[None]] = set()
        self.vault: ObsidianVault | None = None
        self.on_change: Callable[[BrainEvent], Awaitable[None]] | None = None
        self.on_recall: Callable[[list[int]], Awaitable[None]] | None = None
        self.on_forget: Callable[[], Awaitable[None]] | None = None

    async def open(self) -> None:
        """Carga el índice en segundo plano; mientras tanto solo está disponible el perfil."""
        for attempt in range(INDEX_OPEN_ATTEMPTS):
            try:
                await asyncio.to_thread(self.index.open, self.store.active_memories())
            except Exception as error:
                # Solo se muestra el último intento: los anteriores suelen ser un reinicio normal.
                if attempt == INDEX_OPEN_ATTEMPTS - 1:
                    traceback.print_exc()
                    print(f"[Memory] SEARCH INDEX UNAVAILABLE: {error}", flush=True)
                    return
                await asyncio.sleep(INDEX_RETRY_SECONDS)
            else:
                print("[Memory] search index ready" if self.index.is_ready else "[Memory] search by meaning is off", flush=True)
                await self.publish()
                return

    async def close(self) -> None:
        """Espera a que terminen las extracciones en curso y cierra el índice."""
        if self.pending:
            await asyncio.gather(*self.pending, return_exceptions=True)
        await asyncio.to_thread(self.index.close)

    async def recall(self, query: str) -> str | None:
        """Busca lo que Nova debería tener presente para este mensaje.

        Args:
            query: Mi mensaje. Ejemplo: `"¿Te acuerdas de cómo se llama mi perra?"`.

        Returns:
            La nota para el modelo, o `None` si no recuerda nada relevante. Ejemplo:
            `"What you remember, from past conversations. ...\n- (3 day(s) ago) Su perra se
            llama Mia."`.
        """
        profile = self.store.profile_memories(PROFILE_IMPORTANCE, PROFILE_LIMIT)
        related = await self._search(query)

        # El perfil va primero; un recuerdo no se repite si aparece en ambas listas.
        known = {memory.id for memory in profile}
        memories = profile + [memory for memory in related if memory.id not in known]
        if not memories:
            return None

        # La vista del cerebro enciende solo lo que este mensaje trajo a la mente: el perfil
        # siempre está presente, así que encenderlo no diría nada.
        if self.on_recall:
            await self.on_recall([memory.id for memory in related])

        lines = "\n".join(describe_memory(memory) for memory in memories)
        return (
            "What you remember, from past conversations. Some of it may have nothing to do with "
            f"this message; use it only when it fits, naturally.\n{lines}"
        )

    async def build_brain(self) -> BrainEvent:
        """Reúne lo que muestra la vista del cerebro.

        Returns:
            Los recuerdos, sus conexiones y lo que siente Nova ahora.
        """
        memories = self.store.active_memories()
        links = await asyncio.to_thread(self._links, memories)
        return BrainEvent(
            memories=memories, links=links, mood=self.emotional_state.current().components
        )

    async def publish(self) -> None:
        """Actualiza Obsidian y avisa a la vista del cerebro. Un fallo aquí no afecta a Nova."""
        try:
            brain = await self.build_brain()
            if self.vault:
                await asyncio.to_thread(self.vault.export, brain.memories, brain.links, brain.mood)
            if self.on_change:
                await self.on_change(brain)
        except Exception:
            traceback.print_exc()


    def _links(self, memories: list[Memory]) -> list[BrainLink]:
        """Calcula las conexiones entre recuerdos con significado parecido.

        Args:
            memories: Recuerdos vigentes.

        Returns:
            Las conexiones, sin repetir un par en sentido contrario.
        """
        if not self.index.is_ready:
            return []

        active = {memory.id for memory in memories}
        seen: set[tuple[int, int]] = set()
        links: list[BrainLink] = []
        for memory in memories:
            for hit in self.index.neighbors(memory.id, LINK_NEIGHBORS):
                pair = (min(memory.id, hit.memory_id), max(memory.id, hit.memory_id))
                if hit.memory_id in active and hit.score >= MIN_LINK_STRENGTH and pair not in seen:
                    seen.add(pair)
                    links.append(BrainLink(source=pair[0], target=pair[1], strength=hit.score))
        return links

    def remember_later(self, user_input: str, reply: str, source_id: int | None = None) -> None:
        """Lanza la extracción de recuerdos sin retrasar la respuesta.

        Args:
            user_input: Mi mensaje. Ejemplo: `"Mañana empiezo clases de natación."`.
            reply: Respuesta de Nova. Ejemplo: `"¡Qué bien! ¿A qué hora es tu clase?"`.
            source_id: Mi mensaje en la base, del que sale el recuerdo; `None` sin memoria
                persistente. Ejemplo: `1836`.
        """
        # Se conserva la referencia a la tarea para que no se pierda antes de terminar.
        task = asyncio.create_task(self._remember(user_input, reply, source_id))
        self.pending.add(task)
        task.add_done_callback(self.pending.discard)

    async def _search(self, query: str) -> list[Memory]:
        """Busca recuerdos por significado y los ordena considerando su peso emocional.

        Args:
            query: Texto de búsqueda. Ejemplo: `"¿Te acuerdas de cómo se llama mi perra?"`.

        Returns:
            Los recuerdos más relevantes.
        """
        if not self.index.is_ready:
            return []
        try:
            hits = await asyncio.to_thread(self.index.search, query, SEARCH_CANDIDATES)
        except Exception:
            traceback.print_exc()
            return []

        # Descarta lo que no se parece.
        similar = [hit for hit in hits if hit.score >= MIN_SIMILARITY]
        memories = self.store.memories_by_id([hit.memory_id for hit in similar])

        def relevance(memory: Memory) -> float:
            """Combina el parecido del recuerdo con su emoción y su importancia.

            Args:
                memory: Recuerdo candidato.

            Returns:
                Su puntaje; mayor es más relevante. Ejemplo: `0.728`.
            """
            score = next(hit.score for hit in similar if hit.memory_id == memory.id)
            return (
                score + memory.intensity * EMOTION_WEIGHT + memory.importance * IMPORTANCE_WEIGHT
            )

        return sorted(memories, key=relevance, reverse=True)[:RECALL_LIMIT]

    async def forget_by_id(self, memory_id: int) -> list[Memory]:
        """Borra un recuerdo concreto y los mensajes que lo mencionan.

        Args:
            memory_id: Recuerdo que se va a borrar. Ejemplo: `57`.

        Returns:
            Los recuerdos borrados.
        """
        async with self.lock:
            targets = self.store.memories_by_id([memory_id])
            terms: list[str] = []

            # El modelo solo aporta palabras para limpiar los mensajes; qué borrar ya está decidido.
            # Si falla, el recuerdo se borra de todos modos.
            if targets:
                try:
                    terms = (await self.eraser.decide(f"Olvida esto: {targets[0].content}")).search_terms
                except Exception:
                    traceback.print_exc()
            forgotten = await self.eraser.erase([memory_id], terms)
        await self.publish()
        return forgotten

    async def forget_from_request(self, user_input: str) -> list[Memory]:
        """Interpreta lo que quiero olvidar y lo borra.

        Args:
            user_input: Mensaje con el que lo pedí. Ejemplo: `"Olvida lo que te conté de Mia."`.

        Returns:
            Los recuerdos borrados.
        """
        # Espera a las extracciones en curso: un recuerdo a medio guardar no debe escaparse.
        async with self.lock:
            decision = await self.eraser.decide(user_input)
            forgotten = await self.eraser.erase(decision.memory_ids, decision.search_terms)
        await self.publish()
        return forgotten

    async def _remember(self, user_input: str, reply: str, source_id: int | None) -> None:
        """Extrae recuerdos de un intercambio y los guarda.

        Un fallo aquí no debe afectar la conversación, solo se pierde ese recuerdo.

        Args:
            user_input: Mi mensaje. Ejemplo: `"Mañana empiezo clases de natación."`.
            reply: Respuesta de Nova. Ejemplo: `"¡Qué bien! ¿A qué hora es tu clase?"`.
            source_id: Mi mensaje en la base, del que sale el recuerdo; `None` sin memoria
                persistente. Ejemplo: `1836`.
        """
        # Una a la vez, para que dos extracciones seguidas no dupliquen el mismo recuerdo.
        async with self.lock:
            try:
                saved = await self.extractor.extract(user_input, reply, source_id)
            except Exception:
                traceback.print_exc()
                return
        if saved:
            await self.publish()
