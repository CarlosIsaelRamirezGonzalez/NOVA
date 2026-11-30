"""Nova presenta su propio proyecto: pasa las diapositivas y habla de cada una."""

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from aiohttp import ClientSession

from services.agents.llms_service import LLMService
from services.agents.presentation_outline import SLIDES
from services.desktop import mac_desktop
from services.schemas import ChatMessage, ChatRequest
from services.voice.tts_service import TTSService

TokenHandler = Callable[[str], Awaitable[None]]
AudioHandler = Callable[[bytes], Awaitable[None]]

# "Preséntate", "¿por qué no te presentas?", "¿puedes presentarte?", "haz tu presentación".
# Whisper a veces quita el acento. "Te presento a Mia" es otra cosa y no entra.
PRESENTATION_REQUEST = re.compile(
    r"\b(?:pres[eé]nta(?:te|nos)|presentarte|te present[ae]s|tu presentaci[oó]n"
    r"|presenta(?:r)? (?:el|tu) proyecto)\b",
    re.IGNORECASE,
)
WAKE_PREFIX = re.compile(r"^\W*(?:(?:oye|hey)\s+)?(?:nova\b)?[\s,.:;!¡¿-]*", re.IGNORECASE)
# "Preséntate con Mia, que acaba de llegar" es otra cosa: solo vale una frase corta.
REQUEST_MAX_WORDS = 10
# ElevenLabs entrega MP3 a 128 kbps: con el tamaño se sabe cuánto dura cada audio.
MP3_BYTES_PER_SECOND = 16000
# Si un audio falla, se calcula lo que tardaría en decirse para no adelantar la diapositiva.
CHARS_PER_SECOND = 15
PAUSE_BETWEEN_SLIDES = 0.3
# Cuánto de lo ya dicho ve el modelo, para no repetirse.
RECENT_SEGMENTS = 3
PRESENTER_PROMPT = (
    "You are Nova, a small AI companion that Carlos built. Right now you are giving a live talk "
    "about yourself to Carlos's group, with slides behind you. Your words are spoken aloud by a "
    "voice.\n\n"
    "Speak Mexican Spanish in first person, warm, playful and sure of yourself, like someone "
    "telling her own story. Talk to the group (\"ustedes\"), never to Carlos; mention him in "
    "third person.\n\n"
    "Each message gives you one slide: its title and the facts for it. Say what matters about "
    "it in your own words. Hard limit: two short sentences, 32 words in total. A long talk loses "
    "the room, so pick the one or two facts that matter most and leave the rest on the slide. "
    "Use only the facts given.\n\n"
    "Go straight into the idea. Never open with \"Ahora\", \"Ahora les cuento\" or any phrase "
    "announcing what comes next, and never open two slides the same way. Don't read the slide, "
    "don't say \"en esta diapositiva\", don't greet again after the first slide, and don't "
    "repeat what you already said. Only the first slide has a greeting, and it is \"Hola\", "
    "since you don't know the time of day; every other slide starts with its idea. Never use "
    "\"ustedes\" as a way to call them. Don't say goodbye until the last slide.\n\n"
    "Write only the words to be spoken: no markdown, no lists, no tags, no emojis, no stage "
    "directions. Write numbers the way they are said."
)


class PresentationService:
    """Da la presentación del proyecto: una diapositiva a la vez, con su explicación en voz."""

    def __init__(self, llm: LLMService, tts: TTSService, model: str, deck: Path) -> None:
        """Guarda los servicios y el archivo.

        Args:
            llm: Cliente de la API de chat.
            tts: Cliente de la API de voz.
            model: Modelo que escribe lo que Nova dice.
            deck: Archivo de la presentación.
        """
        self.llm = llm
        self.tts = tts
        self.model = model
        self.deck = deck

    @staticmethod
    def is_requested(text: str) -> bool:
        """Decide si le pedí a Nova que dé su presentación.

        Args:
            text: Mensaje, posiblemente con su nombre al inicio.

        Returns:
            Si es una petición corta como "preséntate" o "¿por qué no te presentas?".
        """
        message = WAKE_PREFIX.sub("", text, count=1).strip()
        return len(message.split()) <= REQUEST_MAX_WORDS and bool(PRESENTATION_REQUEST.search(message))

    async def present(
        self, session: ClientSession, on_token: TokenHandler, on_audio: AudioHandler, lead_seconds: float = 0.0
    ) -> str:
        """Abre las diapositivas y habla de cada una, pasándolas al ritmo de la voz.

        Mientras suena una diapositiva se prepara la siguiente, para que no haya silencios.

        Args:
            session: Sesión HTTP compartida.
            on_token: Recibe el texto de cada diapositiva.
            on_audio: Recibe el audio de cada diapositiva.
            lead_seconds: Cuánto dura lo que ya está diciendo antes de empezar, para no encimarse.

        Returns:
            Todo lo que dijo.
        """
        spoken: list[str] = []
        # Hora en que termina de sonar lo que ya se mandó a la interfaz.
        quiet_at = time.monotonic() + lead_seconds
        # La primera diapositiva se escribe mientras Keynote abre el archivo, para no perder tiempo.
        upcoming = asyncio.create_task(self._prepare(session, 0, spoken))
        try:
            can_advance = await asyncio.to_thread(mac_desktop.start_slideshow, self.deck)
            for index in range(len(SLIDES)):
                text, audio = await upcoming
                spoken.append(text)
                if index + 1 < len(SLIDES):
                    upcoming = asyncio.create_task(self._prepare(session, index + 1, list(spoken)))
                await asyncio.sleep(max(0.0, quiet_at - time.monotonic()))
                if index and can_advance:
                    can_advance = await asyncio.to_thread(mac_desktop.next_slide)
                await on_token(f"{text}\n\n")
                if audio:
                    await on_audio(audio)
                    seconds = len(audio) / MP3_BYTES_PER_SECOND
                else:
                    seconds = len(text) / CHARS_PER_SECOND
                quiet_at = max(quiet_at, time.monotonic()) + seconds + PAUSE_BETWEEN_SLIDES
            # El turno termina cuando ella termina de hablar, no cuando se mandó el último audio.
            await asyncio.sleep(max(0.0, quiet_at - time.monotonic()))
        finally:
            upcoming.cancel()
        return "\n\n".join(spoken)

    async def _prepare(self, session: ClientSession, index: int, spoken: list[str]) -> tuple[str, bytes | None]:
        """Escribe lo que Nova dice de una diapositiva y genera su audio.

        Args:
            session: Sesión HTTP compartida.
            index: Posición de la diapositiva, desde cero.
            spoken: Lo que ya dijo en las diapositivas anteriores.

        Returns:
            El texto y su audio; el audio es `None` si la voz falló.
        """
        slide = SLIDES[index]
        position = "the first slide" if index == 0 else f"slide {index + 1} of {len(SLIDES)}"
        if index == len(SLIDES) - 1:
            position = "the last slide"
        parts = [f"This is {position}.", f"Title: {slide.title}", f"Facts: {slide.points}"]
        if spoken:
            parts.append("What you just said:\n" + "\n".join(spoken[-RECENT_SEGMENTS:]))
        request = ChatRequest(
            model=self.model,
            messages=[
                ChatMessage(role="system", content=PRESENTER_PROMPT),
                ChatMessage(role="user", content="\n\n".join(parts)),
            ],
        )
        text = (await self.llm.complete(request)).strip()
        return text, await self.tts.text_to_audio(session, text, index)
