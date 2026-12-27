"""El micrófono de la Mac: encenderlo para una pantalla y convertir lo que oye en turnos.

El micrófono escucha en su propio hilo. Todo lo que avisa se pasa al hilo del servidor antes de
tocar nada, con `call_soon_threadsafe`.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from nova.server.screens import ClientSocket, Screens, send
from nova.server.turns import TurnRunner
from nova.server.voice_recognition import VoiceRecognition
from services.agents.agm import AgentManager
from services.agents.turn.intents import VOICE_REQUEST
from services.schemas import HeardEvent, ListenStateEvent, SoundEvent

# El micrófono usa librerías que solo están en la Mac: se importan al encenderlo.
if TYPE_CHECKING:
    import numpy as np

    from services.voice.listening_service import ListeningService, ListenState


class VoiceInput:
    """Lleva el micrófono del servidor y responde lo que oye, a la pantalla que lo encendió."""

    def __init__(
        self,
        wake_model_path: Path,
        whisper_model_path: Path,
        screens: Screens,
        turns: TurnRunner,
        recognition: VoiceRecognition,
        agent: AgentManager,
        sound_model_path: Path | None = None,
    ) -> None:
        """Prepara el micrófono sin encenderlo.

        Args:
            wake_model_path: Modelo de Vosk que detecta "Oye Nova". Ejemplo:
                `Path(".../Nova/data/models/vosk-model-small-es-0.42")`.
            whisper_model_path: Modelo de Whisper que transcribe. Ejemplo:
                `Path(".../Nova/data/models/whisper/ggml-small.bin")`.
            screens: Pantallas a las que se avisa en qué va la escucha.
            turns: Responde lo que se oye.
            recognition: Revisa si soy yo y aprende mi voz.
            agent: Sabe si me despedí.
            sound_model_path: Modelo que reconoce ruidos del cuarto; sin él no se escuchan ruidos.
                Ejemplo: `Path(".../Nova/data/models/sound")`, o `None` sin vistazos.
        """
        from services.voice.listening_service import ListeningService

        self.listening: "ListeningService" = ListeningService(
            wake_model_path, whisper_model_path, self._on_state, self._on_heard, self._on_wake
        )
        if sound_model_path:
            from services.voice.sound_event_service import SoundEventService

            self.listening.sounds = SoundEventService(sound_model_path, self._on_sound)
        self.screens = screens
        self.turns = turns
        self.recognition = recognition
        self.agent = agent
        # La pantalla que encendió el micrófono: ahí se muestra lo que se oye.
        self.socket: ClientSocket | None = None
        self.camera_on = False
        self.voice_turn: asyncio.Task[None] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        # Quién se entera de otra voz o de un ruido raro; los vistazos lo conectan.
        self.on_stranger: Callable[[str], None] | None = None
        self.on_sound: Callable[[SoundEvent], None] | None = None

    def start(self) -> None:
        """Recuerda el hilo del servidor, al que se pasan los avisos del micrófono."""
        self.loop = asyncio.get_running_loop()

    async def stop(self) -> None:
        """Apaga el micrófono al cerrar el servidor."""
        await asyncio.to_thread(self.listening.stop)

    async def set_listening(self, socket: ClientSocket, enabled: bool) -> None:
        """Enciende o apaga el micrófono, sin trabar el servidor mientras se abre.

        Args:
            socket: Pantalla que lo pidió; a ella se responde lo que se oiga.
            enabled: Si debe quedar escuchando. Ejemplo: `True`.
        """
        if enabled:
            self.socket = socket
            self.listening.set_gate(True)
            self.listening.start()
        else:
            self.socket = None
            await asyncio.to_thread(self.listening.stop)
            print("[Listen] microphone off", flush=True)

    def set_gate(self, socket: ClientSocket, is_open: bool, camera_on: bool) -> None:
        """Abre o cierra el paso del audio mientras Nova habla, si lo pide la pantalla que escucha.

        Otra pantalla, sin turno en curso, abriría el micrófono mientras Nova todavía habla.

        Args:
            socket: Pantalla que lo pide.
            is_open: Si se puede escuchar ahora. Ejemplo: `False` mientras Nova habla.
            camera_on: Si la cámara está encendida, para el turno que se inicie por voz. Ejemplo:
                `True`.
        """
        if socket is self.socket:
            self.listening.set_gate(is_open)
            self.camera_on = camera_on

    async def screen_closed(self, socket: ClientSocket) -> None:
        """Pasa el micrófono a otra pantalla abierta; sin ninguna, no se queda encendido.

        Args:
            socket: Pantalla que se cerró; ya no está entre las abiertas.
        """
        if socket is not self.socket:
            return
        self.socket = self.screens.any_open()
        if self.socket is None:
            await self.set_listening(socket, False)
        if self.voice_turn and not self.voice_turn.done():
            self.voice_turn.cancel()
            await asyncio.gather(self.voice_turn, return_exceptions=True)

    def _from_thread(self, callback: Callable[..., Any], *args: Any) -> None:
        """Pasa un aviso del hilo del micrófono al hilo del servidor.

        Args:
            callback: Lo que se hace con el aviso, ya en el hilo del servidor.
            args: Sus datos.
        """
        if self.loop:
            self.loop.call_soon_threadsafe(callback, *args)

    def _on_state(self, state: "ListenState") -> None:
        """Recibe un cambio de estado desde el hilo del micrófono y lo pasa a las pantallas.

        Args:
            state: Estado nuevo.
        """
        print(f"[Listen] {state}", flush=True)
        if self.loop:
            event = ListenStateEvent(state=state)
            asyncio.run_coroutine_threadsafe(self.screens.broadcast(event), self.loop)

    def _on_heard(self, text: str, samples: "np.ndarray") -> None:
        """Recibe una petición transcrita desde el hilo del micrófono.

        Args:
            text: Petición transcrita. Ejemplo: `"¿Qué clima hace en Monterrey?"`.
            samples: Su audio, solo en memoria.
        """
        self._from_thread(self._start_voice_turn, text, samples)

    def _on_wake(self) -> None:
        """Recibe desde el hilo del micrófono que llamaron a Nova sin pedir nada más."""
        self._from_thread(self._start_greeting)

    def _on_sound(self, event: SoundEvent) -> None:
        """Recibe desde el hilo del micrófono un sonido fuera de lo normal.

        Args:
            event: Sonido reconocido.
        """
        if self.on_sound:
            self._from_thread(self.on_sound, event)

    def _can_answer(self) -> ClientSocket | None:
        """Revisa que haya a quién responder y que Nova esté libre.

        Returns:
            La pantalla que escucha, o `None` si no se puede responder ahora.
        """
        socket = self.socket
        if socket is None or socket.closed or self.turns.busy:
            return None
        return socket

    def _start_greeting(self) -> None:
        """Empieza el saludo, si hay una pantalla abierta y Nova está libre."""
        socket = self._can_answer()
        if socket is None:
            print("[Listen] no greeting: Nova is busy or no screen is open", flush=True)
            return
        # Se cierra el paso de audio de inmediato: su propia voz no debe volver a entrar.
        self.listening.set_gate(False)
        self.voice_turn = asyncio.create_task(self.turns.greet(socket))

    def _start_voice_turn(self, text: str, samples: "np.ndarray") -> None:
        """Inicia un turno con lo que se oyó, si Nova está libre.

        Args:
            text: Petición transcrita. Ejemplo: `"¿Qué clima hace en Monterrey?"`.
            samples: Su audio, para saber si soy yo o para aprender mi voz.
        """
        socket = self._can_answer()
        if socket is None:
            print("[Listen] ignored: Nova is busy or no screen is open", flush=True)
            return
        # Se cierra el paso de audio de inmediato: su propia voz no debe volver a entrar.
        self.listening.set_gate(False)
        self.voice_turn = asyncio.create_task(self._answer(socket, text, samples))

    async def _answer(self, socket: ClientSocket, text: str, samples: "np.ndarray") -> None:
        """Muestra lo que se oyó y responde, si lo dije yo.

        Args:
            socket: Pantalla que escucha.
            text: Petición transcrita. Ejemplo: `"¿Qué clima hace en Monterrey?"`.
            samples: Su audio.
        """
        recognition = self.recognition
        # Si ya conoce mi voz, solo me responde a mí: lo que diga otra persona ni se muestra,
        # ni gasta un turno, ni llega a Claude.
        enrolling = recognition.is_enrolling()
        voice = None if enrolling else await recognition.check(samples)
        if not enrolling and not recognition.is_allowed(voice):
            reason = "not Carlos" if voice else "too short to tell and not recognized recently"
            print(f"[Voice] ignored: {reason}", flush=True)
            self.listening.set_gate(True)
            # Alguien más está con él: Nova no le responde, pero voltea a ver.
            if voice is not None and self.on_stranger:
                self.on_stranger(text)
            return

        await send(socket, HeardEvent(text=text))

        # Mientras aprende mi voz, lo que digo no es una petición: solo se escucha.
        if enrolling:
            await recognition.continue_enrollment(socket, samples)
            return
        if recognition.voices and VOICE_REQUEST.search(text):
            await recognition.start_enrollment(socket, text, samples)
            return

        await self.turns.run(socket, text, self.camera_on, spoken=True, voice=voice)
        # Si me despedí, se termina la plática: para volver a hablarle, la llamo otra vez.
        if self.agent.said_goodbye:
            self.listening.end_conversation()
