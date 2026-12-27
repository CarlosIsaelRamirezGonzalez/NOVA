"""Vistazos por su cuenta: Nova mira por la cámara al oír otra voz, un ruido raro, o de rutina.

Solo en la Mac, donde oye el cuarto y vive todo el día. Lo que ve lo interpreta Haiku, y Nova solo
habla si importa; si no, queda como contexto.
"""

import asyncio
import time
import traceback

from pydantic import BaseModel

from nova.server.listening import VoiceInput
from nova.server.photos import PhotoTaker
from nova.server.screens import send
from nova.server.texts import SPOKE_ON_OWN_NOTE
from nova.server.turns import TurnRunner
from nova.server.voice_recognition import VoiceRecognition
from services.agents.agm import AgentManager
from services.schemas import GlanceKind, ProactiveEvent, SoundEvent

# Nunca dos vistazos seguidos, y cada motivo con su propia espera.
GLANCE_MIN_GAP_SECONDS = 60.0
GLANCE_COOLDOWNS: tuple[tuple[str, float], ...] = (("voice", 600.0), ("sound", 180.0), ("routine", 0.0))
# Las fotos que pido a propósito no deben quedarse sin cupo por los vistazos.
AMBIENT_PHOTO_RESERVE = 10


class GlanceClock(BaseModel):
    """Cuándo miró Nova por su cuenta por última vez, en segundos de `time.monotonic`.

    Attributes:
        last_any: El último vistazo, por cualquier motivo.
        last_voice: El último por oír otra voz.
        last_sound: El último por un ruido.
        last_routine: El último de rutina.
    """

    last_any: float = float("-inf")
    last_voice: float = float("-inf")
    last_sound: float = float("-inf")
    last_routine: float = float("-inf")


class Glances:
    """Decide cuándo mirar, mira y habla solo si lo que vio importa."""

    def __init__(
        self,
        agent: AgentManager,
        voice_input: VoiceInput,
        turns: TurnRunner,
        photos: PhotoTaker,
        recognition: VoiceRecognition,
        minutes: int,
    ) -> None:
        """Prepara los vistazos y se conecta a lo que oye el micrófono.

        Args:
            agent: Interpreta la foto y guarda lo visto como contexto.
            voice_input: El micrófono; los vistazos se responden en su pantalla.
            turns: Mirar y hablar ocupan un turno, como cualquier respuesta.
            photos: Pide la foto.
            recognition: Mientras aprende mi voz no se mira.
            minutes: Cada cuánto da un vistazo de rutina; 0 lo apaga. Ejemplo: `20`.
        """
        self.agent = agent
        self.voice_input = voice_input
        self.turns = turns
        self.photos = photos
        self.recognition = recognition
        self.minutes = minutes
        self.clock = GlanceClock()
        self.tasks: set[asyncio.Task[None]] = set()
        voice_input.on_stranger = self.after_stranger
        voice_input.on_sound = self.after_sound

    def start(self) -> None:
        """Empieza los vistazos de rutina, si están encendidos."""
        if self.minutes:
            self.tasks.add(asyncio.create_task(self._keep_glancing()))

    async def stop(self) -> None:
        """Cancela los vistazos en curso."""
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)

    def after_stranger(self, text: str) -> None:
        """Voltea a ver tras oír una voz que no es la mía.

        Args:
            text: Lo que dijo esa voz. Ejemplo: `"¿Ya cenaste?"`.
        """
        self.soon("voice", f'you heard a voice that is not Carlos\'s say: "{text[:200]}"')

    def after_sound(self, event: SoundEvent) -> None:
        """Voltea a ver después de un ruido raro.

        Args:
            event: Sonido reconocido.
        """
        print(f"[Sound] {event.label} ({event.probability:.2f})", flush=True)
        self.soon("sound", f"you heard what sounded like {event.label.lower()} ({event.probability:.0%} sure)")

    def soon(self, kind: GlanceKind, reason: str) -> None:
        """Da un vistazo sin trabar lo que esté pasando.

        Args:
            kind: Qué la hizo mirar.
            reason: El motivo en palabras, para el modelo. Ejemplo:
                `"you heard what sounded like glass (82% sure)"`.
        """
        task = asyncio.create_task(self._glance(kind, reason))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _keep_glancing(self) -> None:
        """Da un vistazo de rutina cada cierto tiempo, mientras el micrófono está encendido."""
        while True:
            await asyncio.sleep(self.minutes * 60)
            if self.voice_input.socket is not None:
                await self._glance("routine", "a routine glance; nothing in particular triggered it")

    def _is_allowed(self, kind: GlanceKind) -> bool:
        """Revisa que se pueda mirar ahora sin molestar ni gastar de más.

        Args:
            kind: Qué la hizo mirar.

        Returns:
            Si puede tomar la foto. Ejemplo: `False` si Nova está respondiendo o miró hace menos
            de un minuto.
        """
        socket = self.voice_input.socket
        if not self.agent.surroundings or socket is None or socket.closed:
            return False
        if self.turns.busy or self.recognition.is_enrolling():
            return False
        if self.photos.budget.remaining() <= AMBIENT_PHOTO_RESERVE:
            return False
        now = time.monotonic()
        cooldown = next(seconds for name, seconds in GLANCE_COOLDOWNS if name == kind)
        last_of_kind = getattr(self.clock, f"last_{kind}")
        return now - self.clock.last_any >= GLANCE_MIN_GAP_SECONDS and now - last_of_kind >= cooldown

    async def _glance(self, kind: GlanceKind, reason: str) -> None:
        """Mira por su cuenta, entiende lo que ve y habla solo si importa.

        Args:
            kind: Qué la hizo mirar.
            reason: El motivo en palabras, para el modelo. Ejemplo:
                `"a routine glance; nothing in particular triggered it"`.
        """
        if not self._is_allowed(kind):
            return
        now = time.monotonic()
        self.clock.last_any = now
        setattr(self.clock, f"last_{kind}", now)
        socket = self.voice_input.socket
        try:
            async with self.turns.lock:
                photo = await self.photos.take(socket, ambient=True)
            if not photo.data_url:
                return
            face = await self.agent.check_face(photo)
            decision = await self.agent.surroundings.interpret(
                photo.data_url, kind, reason, self.agent.recent_conversation(), face
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            traceback.print_exc()
            return
        print(f"[Glance] {kind}: {decision.observation} (speak: {decision.speak})", flush=True)

        # Si mientras tanto empezó una plática, no la interrumpe: lo visto queda como contexto.
        if decision.speak and not self.turns.busy and not socket.closed:
            self.agent.conversation.add_system_note(SPOKE_ON_OWN_NOTE.format(reason=reason))
            listening = self.voice_input.listening
            listening.set_gate(False)
            await send(socket, ProactiveEvent())
            await self.turns.say(socket, decision.say)
            listening.start_conversation()
