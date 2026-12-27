"""Los saludos de Nova al llamarla, y frases fijas cuyo audio se guarda para no pagarlo dos veces."""

import asyncio
import hashlib
import random
from pathlib import Path

from aiohttp import ClientSession

from nova.server.texts import GREETINGS
from services.voice.tts_service import TTSService


class Greeter:
    """Elige el saludo y entrega su audio, generándolo solo la primera vez."""

    def __init__(self, tts: TTSService, voice_id: str, folder: Path) -> None:
        """Prepara los saludos.

        Args:
            tts: Convierte texto en voz.
            voice_id: Voz de Nova; si cambia, los audios guardados ya no sirven. Ejemplo:
                `"iV6xDQ4wcM3ZcXDx30GB"`.
            folder: Dónde se guardan los audios. Ejemplo: `Path(".../Nova/data/greetings")`.
        """
        self.tts = tts
        self.voice_id = voice_id
        self.folder = folder
        self.last: str | None = None

    def choose(self) -> str:
        """Elige un saludo distinto del anterior.

        Returns:
            El saludo. Ejemplo: `"¿Qué onda?"`.
        """
        greeting = random.choice([text for text in GREETINGS if text != self.last])
        self.last = greeting
        return greeting

    async def audio(self, session: ClientSession, text: str) -> bytes | None:
        """Lee el audio de una frase fija, y lo genera la primera vez.

        Args:
            session: Sesión HTTP compartida.
            text: La frase. Ejemplo: `"Aquí estoy."`.

        Returns:
            El audio en MP3, o `None` si no se pudo generar. Ejemplo: `b"\\xff\\xf3\\xc4\\x00..."`.
        """
        key = hashlib.sha256(f"{self.voice_id}:{text}".encode()).hexdigest()[:16]
        path = self.folder / f"{key}.mp3"
        if path.exists():
            return await asyncio.to_thread(path.read_bytes)
        audio = await self.tts.text_to_audio(session, text, 0)
        if audio:
            path.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(path.write_bytes, audio)
        return audio
