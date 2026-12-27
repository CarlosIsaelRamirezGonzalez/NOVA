"""Los turnos de conversación: uno a la vez, y todo lo que producen va a su pantalla.

El candado vive aquí y solo aquí: responder, decir una frase fija, saludar o dar un vistazo pasan
por `TurnRunner.lock`, así que Nova nunca habla de dos cosas al mismo tiempo.
"""

import asyncio
import time
import traceback
from collections.abc import Callable

from aiohttp import ClientSession

from nova.server.browser import BrowserRemote
from nova.server.greetings import Greeter
from nova.server.photos import PhotoTaker
from nova.server.screens import ClientSocket, Screens, send
from nova.server.texts import TURN_FAILED_MESSAGE
from services.agents.agm import AgentManager
from services.agents.turn.channel import ActivityEvent, TurnInput
from services.agents.turn.gestures import gesture_message
from services.schemas import (
    BrowserAction,
    BrowserResultRequest,
    DoneEvent,
    EmotionBlend,
    EmotionComponent,
    EmotionEvent,
    ErrorEvent,
    Gesture,
    GestureReactionEvent,
    GreetingEvent,
    InterruptedEvent,
    MoveEvent,
    PhotoResult,
    TokenEvent,
    VoiceCheck,
)

# Reaccionar a un gesto gasta una llamada al modelo, así que tiene un límite.
GESTURE_COOLDOWN_SECONDS = 30
GREETING_MOOD = EmotionComponent(name="happy", intensity=0.5)

# Da la sesión HTTP, que solo existe después de arrancar el servidor.
SessionProvider = Callable[[], ClientSession]


class TurnOutput:
    """El canal de un turno (`TurnChannel`): todo va a la pantalla con la que se está platicando."""

    def __init__(
        self,
        socket: ClientSocket,
        screens: Screens,
        photos: PhotoTaker,
        browser: BrowserRemote,
        browser_socket: ClientSocket | None,
    ) -> None:
        """Prepara la salida de un turno.

        Args:
            socket: Pantalla con la que se platica.
            screens: Todas las pantallas, para lo que debe verse en todas.
            photos: Pide fotos a la pantalla.
            browser: Usa el navegador.
            browser_socket: Navegador que se puede usar en este turno, si hay alguno.
        """
        self.socket = socket
        self.screens = screens
        self.photos = photos
        self.browser = browser
        self.browser_socket = browser_socket

    @property
    def can_browse(self) -> bool:
        """Indica si hay un navegador que Nova pueda usar en este turno.

        Returns:
            Si Chrome está conectado para este turno. Ejemplo: `False` sin la extensión.
        """
        return self.browser_socket is not None

    async def token(self, text: str) -> None:
        """Envía un fragmento de la respuesta.

        Args:
            text: Texto que se va a mostrar. Ejemplo: `"Claro, "`.
        """
        await send(self.socket, TokenEvent(text=text))

    async def audio(self, data: bytes) -> None:
        """Envía el audio de una oración.

        Args:
            data: El MP3. Ejemplo: `b"\\xff\\xf3\\xc4\\x00..."`.
        """
        await self.socket.send_bytes(data)

    async def emotion(self, blend: EmotionBlend) -> None:
        """Envía cómo se siente Nova.

        Args:
            blend: Emociones que debe mostrar el personaje.
        """
        feelings = ", ".join(f"{item.name} {item.intensity:.2f}" for item in blend.components)
        print(f"[Emotion] {feelings or 'calm'}", flush=True)
        await send(self.socket, EmotionEvent(components=blend.components))

    async def photo(self, ignore_cooldown: bool = False) -> PhotoResult:
        """Pide una foto a la pantalla.

        Args:
            ignore_cooldown: Si no hace falta la espera entre fotos. Ejemplo: `False`.

        Returns:
            La foto, o el motivo por el que no se obtuvo.
        """
        return await self.photos.take(self.socket, ignore_cooldown)

    async def browse(self, action: BrowserAction) -> BrowserResultRequest:
        """Hace una acción en el navegador de este turno.

        Args:
            action: Qué hacer.

        Returns:
            Lo que pasó.
        """
        return await self.browser.act(self.browser_socket, action)

    async def activity(self, event: ActivityEvent) -> None:
        """Avisa que busca, escribe en otra app o usa el navegador, o a dónde moverse.

        Args:
            event: Inicio o final de la actividad, o el lugar a donde ir.
        """
        # Quien se mueve es la ventana flotante, aunque se lo pidas desde la ventana completa.
        if isinstance(event, MoveEvent):
            await self.screens.broadcast(event)
            return
        await send(self.socket, event)


class TurnRunner:
    """Corre un turno a la vez: responder, decir una frase fija, saludar, reaccionar a un gesto."""

    def __init__(
        self,
        agent: AgentManager,
        screens: Screens,
        photos: PhotoTaker,
        browser: BrowserRemote,
        greeter: Greeter,
        session: SessionProvider,
        after_turn: Callable[[], None] | None = None,
    ) -> None:
        """Prepara los turnos.

        Args:
            agent: Orquesta cada respuesta con Claude y ElevenLabs.
            screens: Las pantallas abiertas.
            photos: Pide fotos.
            browser: Usa el navegador.
            greeter: Saludos y su audio guardado.
            session: Da la sesión HTTP compartida.
            after_turn: Se llama al terminar bien cada respuesta; la web sube ahí la memoria.
        """
        self.agent = agent
        self.screens = screens
        self.photos = photos
        self.browser = browser
        self.greeter = greeter
        self.session = session
        self.after_turn = after_turn
        self.lock = asyncio.Lock()
        self.last_gesture_at: float | None = None

    @property
    def busy(self) -> bool:
        """Indica si hay un turno en curso.

        Returns:
            Si Nova está ocupada. Ejemplo: `True` mientras responde.
        """
        return self.lock.locked()

    async def run(
        self,
        socket: ClientSocket,
        text: str,
        camera_on: bool,
        spoken: bool = False,
        voice: VoiceCheck | None = None,
        browser_on: bool = False,
    ) -> None:
        """Responde un mensaje y envía a la pantalla todo lo que produzca.

        Args:
            socket: Pantalla con la que se platica.
            text: Mensaje del usuario. Ejemplo: `"¿Qué tal estuvo tu día?"`.
            camera_on: Si la cámara está encendida en este momento. Ejemplo: `True`.
            spoken: Si llegó por el micrófono de la Mac. Ejemplo: `False` si se escribió.
            voice: Si la voz era la mía.
            browser_on: Si le hablo desde la extensión de Chrome, que puede usar el navegador.
                Ejemplo: `False`.
        """
        # Desde el panel, el navegador es el de esa misma conexión; si no, el que prestó Chrome.
        browser_socket = socket if browser_on else self.browser.lent()
        output = TurnOutput(socket, self.screens, self.photos, self.browser, browser_socket)

        async with self.lock:
            try:
                turn = TurnInput(
                    text=text, camera_on=camera_on, spoken=spoken, voice=voice, from_panel=browser_on
                )
                await self.agent.run_turn(self.session(), turn, output)
                await send(socket, DoneEvent())
                if self.after_turn:
                    self.after_turn()
            except asyncio.CancelledError:
                raise
            except Exception:
                # El detalle queda en la terminal; a la pantalla no llegan respuestas de la API.
                traceback.print_exc()
                await send(socket, ErrorEvent(message=TURN_FAILED_MESSAGE))

    async def say(self, socket: ClientSocket, text: str, user_text: str | None = None) -> None:
        """Dice una frase fija con su voz, sin pasar por el modelo.

        Args:
            socket: Pantalla que lo muestra.
            text: Lo que dice Nova. Ejemplo: `"Va, escucho tu voz un momento."`.
            user_text: Lo que pedí, si debe quedar en el historial. Ejemplo:
                `"Aprende mi voz"`, o `None`.
        """
        async with self.lock:
            try:
                if user_text:
                    self.agent.conversation.add_user_message(user_text)
                await send(socket, TokenEvent(text=text))
                audio = await self.agent.tts.text_to_audio(self.session(), text, 0)
                if audio:
                    await socket.send_bytes(audio)
                self.agent.conversation.add_assistant_message(text)
                await send(socket, DoneEvent())
            except asyncio.CancelledError:
                raise
            except Exception:
                traceback.print_exc()
                await send(socket, ErrorEvent(message=TURN_FAILED_MESSAGE))

    async def greet(self, socket: ClientSocket) -> None:
        """Saluda sin pasar por el modelo: es inmediato y no gasta en la API.

        Args:
            socket: Pantalla que debe mostrar el saludo.
        """
        async with self.lock:
            try:
                await send(socket, GreetingEvent())
                blend = self.agent.emotional_state.absorb(EmotionBlend(components=[GREETING_MOOD]))
                await send(socket, EmotionEvent(components=blend.components))
                # Nunca repite el mismo saludo dos veces seguidas.
                greeting = self.greeter.choose()
                await send(socket, TokenEvent(text=greeting))
                audio = await self.greeter.audio(self.session(), greeting)
                if audio:
                    await socket.send_bytes(audio)
                self.agent.conversation.add_assistant_message(greeting)
                await send(socket, DoneEvent())
            except asyncio.CancelledError:
                raise
            except Exception:
                traceback.print_exc()
                await send(socket, ErrorEvent(message=TURN_FAILED_MESSAGE))

    async def interrupt(self, socket: ClientSocket, turn: asyncio.Task[None] | None) -> None:
        """Detiene el turno en curso y le hace saber a la pantalla cómo reaccionó Nova.

        Args:
            socket: Pantalla que interrumpió.
            turn: Turno que se corta; puede haber terminado aunque la voz siga sonando.
        """
        turn_is_running = turn is not None and not turn.done()
        blend = self.agent.interrupt(turn_is_running)

        # Cancelar también corta la conexión con el modelo, así no se paga por el resto.
        if turn_is_running:
            turn.cancel()
            await asyncio.gather(turn, return_exceptions=True)

        # La confirmación marca el corte: lo anterior que siga en camino debe descartarse.
        await send(socket, InterruptedEvent())
        await send(socket, EmotionEvent(components=blend.components))
        print(f"[Interrupted] {self.agent.interruptions.count()} recently", flush=True)

    def gesture_allowed(self, gesture: Gesture) -> bool:
        """Comprueba si ya pasó la espera entre reacciones a gestos.

        Args:
            gesture: Gesto detectado; se registra en la terminal.

        Returns:
            Si Nova puede reaccionar ahora. Ejemplo: `False` si reaccionó a otro gesto hace poco.
        """
        now = time.monotonic()
        is_cooling_down = (
            self.last_gesture_at is not None and now - self.last_gesture_at < GESTURE_COOLDOWN_SECONDS
        )
        if is_cooling_down:
            print(f"[Gesture] {gesture} ignored: cooling down", flush=True)
            return False

        self.last_gesture_at = now
        print(f"[Gesture] {gesture}", flush=True)
        return True

    async def react_to_gesture(self, socket: ClientSocket, gesture: Gesture) -> None:
        """Hace que Nova reaccione por su cuenta a un gesto.

        Args:
            socket: Pantalla donde se hizo el gesto.
            gesture: Gesto detectado.
        """
        # La emoción se muestra de inmediato; las palabras tardan unos segundos en llegar.
        blend = self.agent.react_to_gesture(gesture)
        await send(socket, GestureReactionEvent(gesture=gesture))
        await send(socket, EmotionEvent(components=blend.components))
        await self.run(socket, gesture_message(gesture), True)
