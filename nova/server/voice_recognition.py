"""Saber si quien habla por el micrófono de la Mac soy yo, y aprender mi voz cuando se lo pido.

La huella y la comparación son de `VoiceIdentityService`; aquí se decide qué hacer con ellas.
"""

import asyncio
import time
import traceback
from typing import TYPE_CHECKING

from nova.server.screens import ClientSocket, send
from nova.server.texts import (
    TURN_FAILED_MESSAGE,
    VOICE_ENROLL_MORE,
    VOICE_ENROLL_SHORT,
    VOICE_ENROLL_START,
    VOICE_ENROLL_UNAVAILABLE,
    VOICE_ENROLLED,
    VOICE_LEARNED_NOTE,
)
from nova.server.turns import TurnRunner
from services.agents.agm import AgentManager
from services.schemas import ErrorEvent, VoiceCheck

# La comparación de voces usa librerías que solo están en la Mac.
if TYPE_CHECKING:
    import numpy as np

    from services.context.voice_identity_service import VoiceIdentityService

# Para aprender mi voz se juntan unos segundos de frases dichas después de pedirlo.
VOICE_ENROLL_SECONDS = 8.0
VOICE_ENROLL_MAX_PHRASES = 4
VOICE_ENROLL_TIMEOUT_SECONDS = 90.0
# Una frase muy corta ("sí", "va") no alcanza para saber quién habla: vale si hace poco me reconoció.
VOICE_TRUST_SECONDS = 120.0
SAMPLE_RATE = 16000


class VoiceRecognition:
    """Revisa quién habla y junta frases para aprender mi voz."""

    def __init__(
        self,
        voices: "VoiceIdentityService | None",
        gate: bool,
        agent: AgentManager,
        turns: TurnRunner,
    ) -> None:
        """Prepara el reconocimiento.

        Args:
            voices: Huella y comparación de voces; `None` si no hay micrófono en el servidor.
            gate: Si Nova solo me responde a mí (`NOVA_VOICE_GATE`); apagado, responde a cualquiera.
                Ejemplo: `True`.
            agent: Guarda en el historial que aprendió mi voz.
            turns: Dice las frases fijas mientras aprende.
        """
        self.voices = voices
        self.gate = gate
        self.agent = agent
        self.turns = turns
        # Frases que se van juntando para aprender mi voz; `None` si no se está aprendiendo.
        self.clips: "list[np.ndarray] | None" = None
        self.enroll_started = 0.0
        self.verified_at = float("-inf")
        self.loading: asyncio.Task[None] | None = None

    def start(self) -> None:
        """Carga el modelo de voces desde ya, para no retrasar la primera petición."""
        voices = self.voices
        if voices and voices.is_enrolled and voices.is_available:
            self.loading = asyncio.create_task(asyncio.to_thread(voices.load))

    async def check(self, samples: "np.ndarray") -> VoiceCheck | None:
        """Compara la voz de una petición con la mía, en otro hilo para no trabar a Nova.

        Un fallo aquí no debe arruinar la respuesta: simplemente no se sabe quién habló.

        Args:
            samples: Audio de la petición.

        Returns:
            Si soy yo, o `None` si no aplica.
        """
        if not self.voices or not self.gate:
            return None
        try:
            voice = await asyncio.to_thread(self.voices.check, samples)
        except Exception:
            traceback.print_exc()
            return None
        if voice:
            who = "Carlos" if voice.carlos_speaking else "someone else"
            print(f"[Voice] {who} ({voice.similarity:.2f})", flush=True)
        return voice

    def is_allowed(self, voice: VoiceCheck | None) -> bool:
        """Decide si Nova debe responder a lo que se oyó.

        Args:
            voice: Resultado de comparar la voz con la mía; `None` si no se pudo saber.

        Returns:
            Si soy yo. Sin mi voz aprendida, o con `NOVA_VOICE_GATE` apagado, responde a cualquiera.
            Ejemplo: `False` si habló otra persona.
        """
        voices = self.voices
        if not self.gate or not voices or not voices.is_enrolled or not voices.is_available:
            return True
        if voice is not None:
            if voice.carlos_speaking:
                self.verified_at = time.monotonic()
            return voice.carlos_speaking
        # Muy corta para saberlo: vale si hace poco me reconoció, como "sí" en plena plática.
        return time.monotonic() - self.verified_at < VOICE_TRUST_SECONDS

    def is_enrolling(self) -> bool:
        """Dice si está juntando frases para aprender mi voz; si tardé demasiado, lo deja.

        Returns:
            Si la siguiente frase es para aprender mi voz. Ejemplo: `False`.
        """
        if self.clips is None:
            return False
        if time.monotonic() - self.enroll_started > VOICE_ENROLL_TIMEOUT_SECONDS:
            print("[Voice] enrollment expired", flush=True)
            self.clips = None
            return False
        return True

    async def start_enrollment(self, socket: ClientSocket, text: str, samples: "np.ndarray") -> None:
        """Empieza a aprender mi voz: la frase con que lo pedí ya cuenta.

        Args:
            socket: Pantalla que lo muestra.
            text: Lo que dije para pedirlo. Ejemplo: `"Aprende mi voz"`.
            samples: Su audio.
        """
        if not self.voices.is_available:
            await self.turns.say(socket, VOICE_ENROLL_UNAVAILABLE, user_text=text)
            return
        print("[Voice] enrollment started", flush=True)
        self.clips = [samples]
        self.enroll_started = time.monotonic()
        await self.turns.say(socket, VOICE_ENROLL_START, user_text=text)

    async def continue_enrollment(self, socket: ClientSocket, samples: "np.ndarray") -> None:
        """Junta otra frase y, si ya hay suficiente voz, aprende mi voz.

        Args:
            socket: Pantalla que lo muestra.
            samples: Audio de la frase; no se guarda ni su texto ni su audio.
        """
        clips = self.clips
        clips.append(samples)
        seconds = sum(clip.size for clip in clips) / SAMPLE_RATE
        if seconds < VOICE_ENROLL_SECONDS and len(clips) < VOICE_ENROLL_MAX_PHRASES:
            await self.turns.say(socket, VOICE_ENROLL_MORE)
            return

        self.clips = None
        try:
            result = await asyncio.to_thread(self.voices.enroll, clips)
        except Exception:
            traceback.print_exc()
            await send(socket, ErrorEvent(message=TURN_FAILED_MESSAGE))
            return
        print(f"[Voice] enrollment: {result.status} ({result.seconds_used} s)", flush=True)
        if result.status == "learned":
            self.agent.conversation.add_system_note(VOICE_LEARNED_NOTE.format(seconds=round(result.seconds_used)))
            await self.turns.say(socket, VOICE_ENROLLED)
        else:
            await self.turns.say(socket, VOICE_ENROLL_SHORT)
