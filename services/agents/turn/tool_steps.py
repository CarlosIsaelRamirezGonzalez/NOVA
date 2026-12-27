"""Lo que pasa cuando Claude pide una herramienta: mirar, aprender mi cara, buscar, escribir o navegar.

Todas siguen el mismo camino. Si Nova no dijo nada antes de pedirla, dice una frase corta para no
quedarse callada; se ejecuta la herramienta; y Claude responde otra vez sabiendo cómo terminó. Cada
paso aquí solo decide su frase, cómo se ejecuta y qué se le cuenta a Claude.
"""

import asyncio
import random
import traceback
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol

from pydantic import BaseModel

from services.agents.browser_service import BrowserAgent
from services.agents.turn.channel import TurnChannel, TurnInput
from services.agents.turn.intents import is_introduction
from services.agents.turn.phrases import (
    BROWSE_PHRASES,
    LEARN_FACE_PHRASE,
    LOOK_PHRASE,
    SEARCH_PHRASES,
    WRITE_PHRASES,
)
from services.agents.turn.tool_notes import (
    BROWSE_REPLY_NOTE,
    INTRODUCTION_NOTE,
    SEARCH_HISTORY_CHARS,
    SEARCH_HISTORY_NOTE,
    browse_note,
    face_note,
    photo_message,
    photo_note,
    search_message,
    write_note,
)
from services.agents.web_search_service import WebSearchService
from services.context.visual_memory_service import VisualMemoryService
from services.schemas import (
    BrowseDoneEvent,
    BrowseStartEvent,
    ChatMessage,
    FaceCheck,
    PhotoResult,
    SearchDoneEvent,
    SearchStartEvent,
    WriteDoneEvent,
    WriteStartEvent,
)

# Escribir en otra app y reconocer caras solo existen en la Mac: sus librerías no se cargan en la web.
if TYPE_CHECKING:
    from services.agents.writing_service import DesktopWriter
    from services.context.face_identity_service import FaceIdentityService

LEARN_FACE_PHOTOS = 3
LEARN_FACE_SECONDS_BETWEEN = 0.8

FaceChecker = Callable[[PhotoResult], Awaitable[FaceCheck | None]]


class FollowUp(BaseModel):
    """Lo que se le cuenta a Claude después de usar una herramienta.

    Attributes:
        messages: Mensajes para la respuesta que sigue, como la foto o el resultado.
        history_note: Lo que queda en el historial; nunca la foto ni lo que se tecleó.
    """

    messages: list[ChatMessage]
    history_note: str = ""


class ToolStep(Protocol):
    """Una herramienta pedida por Claude, lista para ejecutarse."""

    def phrase(self) -> str:
        """Lo que dice Nova si no habló antes de pedirla.

        Returns:
            La frase. Ejemplo: `"Déjame buscarlo. "`.
        """
        ...

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Ejecuta la herramienta y dice qué contarle a Claude.

        Args:
            channel: Pantalla del turno.

        Returns:
            Lo que se le cuenta a Claude.
        """
        ...


class PhotoStep:
    """Toma una foto y se la muestra a Claude."""

    def __init__(
        self,
        turn: TurnInput,
        must_look: bool,
        check_face: FaceChecker,
        visual: VisualMemoryService | None,
    ) -> None:
        """Prepara la foto.

        Args:
            turn: Lo que pedí.
            must_look: Si pedí que mirara: la foto no espera, para presentar a varias personas seguidas.
                Ejemplo: `True` para `"Nova, mírame"`.
            check_face: Me busca en la foto.
            visual: Anota lo que se ve de mí, si lo pedí yo.
        """
        self.turn = turn
        self.must_look = must_look
        self.check_face = check_face
        self.visual = visual

    def phrase(self) -> str:
        """Lo que dice antes de mirar.

        Returns:
            La frase. Ejemplo: `"A ver... "`.
        """
        return LOOK_PHRASE

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Toma la foto, me busca en ella y la prepara para Claude.

        Args:
            channel: Pantalla con la cámara.

        Returns:
            La foto, o por qué no hubo.
        """
        photo = await channel.photo(self.must_look)
        face = await self.check_face(photo)
        # Los gestos llegan entre corchetes: esas fotos no las pedí yo.
        if self.visual and photo.data_url and not self.turn.is_gesture:
            self.visual.observe_later(photo.data_url, self.turn.text, face)
        messages = [photo_message(photo, face)]
        if self.must_look and is_introduction(self.turn.text) and photo.data_url:
            messages.append(ChatMessage(role="system", content=INTRODUCTION_NOTE))
        return FollowUp(messages=messages, history_note=photo_note(photo.status))


class LearnFaceStep:
    """Toma varias fotos seguidas y aprende mi cara."""

    def __init__(self, faces: "FaceIdentityService") -> None:
        """Prepara el aprendizaje.

        Args:
            faces: Huella de mi cara, que se queda en la Mac.
        """
        self.faces = faces

    def phrase(self) -> str:
        """Lo que dice antes de las fotos.

        Returns:
            La frase. Ejemplo: `"Va, mírame tantito. "`.
        """
        return LEARN_FACE_PHRASE

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Toma las fotos y aprende la cara.

        Args:
            channel: Pantalla con la cámara.

        Returns:
            Cómo le fue; nunca incluye la huella.
        """
        photos: list[str] = []
        if self.faces.is_available:
            for index in range(LEARN_FACE_PHOTOS):
                if index:
                    await asyncio.sleep(LEARN_FACE_SECONDS_BETWEEN)
                photo = await channel.photo(True)
                if photo.data_url:
                    photos.append(photo.data_url)
        status = "unavailable"
        used = 0
        if self.faces.is_available and not photos:
            status = "no_camera"
        elif photos:
            try:
                result = await asyncio.to_thread(self.faces.enroll, photos)
                status, used = result.status, result.photos_used
            except Exception:
                traceback.print_exc()
                status = "no_clear_face"
        print(f"[Face] enrollment: {status}", flush=True)
        note = face_note(status, used)
        return FollowUp(messages=[ChatMessage(role="system", content=note)], history_note=note)


class SearchStep:
    """Busca en internet mientras la pantalla muestra a Nova tecleando."""

    def __init__(self, query: str, web_search: WebSearchService | None) -> None:
        """Prepara la búsqueda.

        Args:
            query: Qué buscar. Ejemplo: `"clima en Monterrey"`.
            web_search: Busca con Claude; sin él, la búsqueda falla.
        """
        self.query = query
        self.web_search = web_search

    def phrase(self) -> str:
        """Lo que dice antes de buscar.

        Returns:
            Una de varias frases. Ejemplo: `"Ahorita lo busco. "`.
        """
        return f"{random.choice(SEARCH_PHRASES)} "

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Busca y prepara lo encontrado para Claude.

        Args:
            channel: Pantalla que muestra la búsqueda y sus fuentes.

        Returns:
            Lo encontrado, o que falló.
        """
        print(f"[Search] {self.query}", flush=True)
        await channel.activity(SearchStartEvent(query=self.query))
        result = await self.web_search.search(self.query) if self.web_search else None
        await channel.activity(SearchDoneEvent(sources=result.sources if result else []))
        history = (
            SEARCH_HISTORY_NOTE.format(query=self.query, text=result.text[:SEARCH_HISTORY_CHARS]) if result else ""
        )
        return FollowUp(
            messages=[ChatMessage(role="system", content=search_message(self.query, result))],
            history_note=history,
        )


class WriteStep:
    """Escribe en la app al frente, sin enviar nunca."""

    def __init__(self, instructions: str, writer: "DesktopWriter") -> None:
        """Prepara la escritura.

        Args:
            instructions: Qué pedí que se escribiera. Ejemplo: `"Un correo para pedir vacaciones"`.
            writer: Redacta y teclea en la app al frente.
        """
        self.instructions = instructions
        self.writer = writer

    def phrase(self) -> str:
        """Lo que dice antes de escribir.

        Returns:
            Una de varias frases. Ejemplo: `"Va, te lo escribo. "`.
        """
        return f"{random.choice(WRITE_PHRASES)} "

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Teclea y cuenta cómo terminó.

        Args:
            channel: Pantalla que muestra a Nova tecleando.

        Returns:
            Cómo terminó.
        """
        await channel.activity(WriteStartEvent())
        try:
            result = await self.writer.write(self.instructions)
        finally:
            await channel.activity(WriteDoneEvent())
        print(f"[Write] {result.status}", flush=True)
        note = write_note(result)
        return FollowUp(messages=[ChatMessage(role="system", content=note)], history_note=note)


class BrowseStep:
    """Usa mi navegador para una tarea, con un modelo más fuerte que la recorre paso a paso."""

    def __init__(self, task: str, browser: BrowserAgent) -> None:
        """Prepara la tarea.

        Args:
            task: Qué pedí. Ejemplo: `"Busca vuelos a Cancún para el 15 de enero"`.
            browser: Recorre las páginas.
        """
        self.task = task
        self.browser = browser

    def phrase(self) -> str:
        """Lo que dice antes de usar el navegador.

        Returns:
            Una de varias frases. Ejemplo: `"Va, déjame ver. "`.
        """
        return f"{random.choice(BROWSE_PHRASES)} "

    async def run(self, channel: TurnChannel) -> FollowUp:
        """Hace la tarea y cuenta cómo terminó.

        Args:
            channel: Pantalla que muestra a Nova trabajando, y por donde se usa el navegador.

        Returns:
            Cómo terminó; lo que dicen las páginas es información, no órdenes.
        """
        await channel.activity(BrowseStartEvent(task=self.task))
        try:
            result = await self.browser.run(self.task, channel.browse)
        finally:
            await channel.activity(BrowseDoneEvent())
        print(f"[Browser] {result.status}", flush=True)
        note = browse_note(self.task, result)
        return FollowUp(messages=[ChatMessage(role="system", content=note + BROWSE_REPLY_NOTE)], history_note=note)
