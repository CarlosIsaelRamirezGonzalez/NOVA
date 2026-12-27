"""La voz de cada turno: pide el audio de cada oración en paralelo y lo entrega en orden."""

import asyncio
from collections.abc import Awaitable, Callable

from aiohttp import ClientSession

from services.agents.turn.phrases import REST_ON_SCREEN_PHRASE
from services.voice.tts_service import TTSService, has_spoken_words, prepare_speech

# La voz es lo que más cuesta. Lo largo y el código se quedan por escrito, en la pantalla.
MAX_SPOKEN_CHARS = 600
CODE_FENCE = "```"
MAX_CONCURRENT_TTS = 4

AudioHandler = Callable[[bytes], Awaitable[None]]


class SpeechPipeline:
    """Genera los audios en paralelo y los entrega en el orden de las frases."""

    def __init__(self, session: ClientSession, tts: TTSService, on_audio: AudioHandler) -> None:
        """Prepara la cola y empieza a entregar audio.

        Args:
            session: Sesión HTTP compartida.
            tts: Servicio que convierte texto en audio.
            on_audio: Función que recibe cada audio ya en orden.
        """
        self.session = session
        self.tts = tts
        self.on_audio = on_audio
        self.limit = asyncio.Semaphore(MAX_CONCURRENT_TTS)
        self.tasks: list[asyncio.Task[bytes | None]] = []
        self.queue: asyncio.Queue[asyncio.Task[bytes | None] | None] = asyncio.Queue()
        self.spoken_chars = 0
        self.voice_stopped = False
        self.delivery = asyncio.create_task(self._deliver())

    def enqueue(self, text: str) -> None:
        """Solicita el audio de una frase sin esperar el resultado.

        Args:
            text: Frase que se va a pronunciar. Ejemplo: `"[laughs] ¡Claro que sí!"`.
        """
        if self.voice_stopped:
            return

        # Lo largo y el código no se leen: avisa una vez y deja de generar audio en este turno.
        if CODE_FENCE in text or self.spoken_chars + len(text) > MAX_SPOKEN_CHARS:
            self.voice_stopped = True
            text = REST_ON_SCREEN_PHRASE

        # Quita las marcas que la voz leería en voz alta.
        text = prepare_speech(text)

        # Un signo o una etiqueta suelta no se pueden pronunciar y harían fallar a la API de voz.
        if not has_spoken_words(text):
            return

        self.spoken_chars += len(text)
        task = asyncio.create_task(self._synthesize(text, len(self.tasks)))
        self.tasks.append(task)
        self.queue.put_nowait(task)

    async def finish(self) -> None:
        """Avisa que no hay más frases y espera a que se entregue todo el audio."""
        self.queue.put_nowait(None)
        await self.delivery

    async def close(self) -> None:
        """Cancela lo que siga pendiente, por ejemplo si el usuario se desconecta."""
        self.delivery.cancel()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(self.delivery, *self.tasks, return_exceptions=True)

    async def _synthesize(self, text: str, index: int) -> bytes | None:
        """Genera un audio respetando el límite de peticiones simultáneas.

        Args:
            text: Frase que se va a pronunciar. Ejemplo: `"[laughs] ¡Claro que sí!"`.
            index: Posición de la frase en la respuesta. Ejemplo: `0` para la primera.

        Returns:
            El audio generado, o `None` si falló. Ejemplo: `b"ID3\\x04\\x00..."`.

        """
        async with self.limit:
            return await self.tts.text_to_audio(self.session, text, index)

    async def _deliver(self) -> None:
        """Entrega los audios en orden, esperando cada uno aunque otros terminen antes."""
        while (task := await self.queue.get()) is not None:
            audio = await task
            if audio is not None:
                await self.on_audio(audio)
