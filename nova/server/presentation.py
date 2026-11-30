"""Nova da la presentación de su proyecto en Keynote cuando le digo "preséntate". Solo en la Mac.

`PresentationService` usa macOS, así que aquí solo se importa para los tipos: la versión web nunca
lo carga.
"""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

from aiohttp import ClientSession

from nova.server.greetings import Greeter
from nova.server.screens import ClientSocket, Screens
from nova.server.texts import PRESENTATION_OPENING
from services.agents.agm import AgentManager
from services.schemas import EmotionBlend, EmotionComponent, MoveEvent

if TYPE_CHECKING:
    from services.agents.presentation_service import PresentationService

PRESENTATION_DECK = Path(__file__).resolve().parents[2] / "docs" / "Nova.pptx"
# Dónde se pone y cómo se ve Nova mientras presenta.
PRESENTATION_PLACE = "bottom_right"
PRESENTATION_MOOD = EmotionBlend(components=[EmotionComponent(name="happy", intensity=0.6)])
# ElevenLabs entrega MP3 a 128 kbps: con el tamaño se sabe cuánto dura un audio.
MP3_BYTES_PER_SECOND = 16000


class Presenter:
    """Da la presentación: se quita a una esquina, habla de cada diapositiva y se despide."""

    def __init__(
        self, talk: "PresentationService", agent: AgentManager, screens: Screens, greeter: Greeter
    ) -> None:
        """Prepara la presentación.

        Args:
            talk: Abre Keynote y escribe lo que dice en cada diapositiva.
            agent: Guarda la plática en el historial.
            screens: Mueve la ventana flotante.
            greeter: Tiene guardado el audio de la frase con que empieza.
        """
        self.talk = talk
        self.agent = agent
        self.screens = screens
        self.greeter = greeter

    def is_requested(self, text: str) -> bool:
        """Revisa si lo que dije es pedirle que se presente.

        Args:
            text: Lo que dije o escribí.

        Returns:
            Si hay que dar la presentación.
        """
        return self.talk.is_requested(text)

    async def present(
        self,
        session: ClientSession,
        socket: ClientSocket,
        text: str,
        send_token: Callable[[str], Awaitable[None]],
        send_emotion: Callable[[EmotionBlend], Awaitable[None]],
    ) -> None:
        """Nova da la presentación del proyecto y, al despedirse, se oculta.

        Se quita a una esquina para no tapar las diapositivas. La plática se guarda solo si
        termina: si la interrumpo, no queda a medias en el historial.

        Args:
            session: Sesión HTTP compartida.
            socket: Pantalla que lo muestra.
            text: Lo que dije para pedirla.
            send_token: Envía el texto de cada diapositiva.
            send_emotion: Envía cómo se ve mientras presenta.
        """
        await self.screens.broadcast(MoveEvent(place=PRESENTATION_PLACE))
        await send_emotion(PRESENTATION_MOOD)
        # Contesta de inmediato, con un audio ya guardado, mientras se abren las diapositivas: así
        # no se queda callada sin que se sepa si oyó.
        lead_seconds = 0.0
        await send_token(f"{PRESENTATION_OPENING}\n\n")
        opening = await self.greeter.audio(session, PRESENTATION_OPENING)
        if opening:
            await socket.send_bytes(opening)
            lead_seconds = len(opening) / MP3_BYTES_PER_SECOND
        talk = await self.talk.present(session, send_token, socket.send_bytes, lead_seconds)
        self.agent.conversation.add_user_message(text)
        self.agent.conversation.add_assistant_message(talk)
        # Como en una despedida: deja de oír la plática y hay que volver a llamarla.
        self.agent.said_goodbye = True
        await self.screens.broadcast(MoveEvent(place="hide"))
