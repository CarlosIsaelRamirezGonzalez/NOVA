"""Lo que recibe un turno y por dónde salen sus resultados.

Antes, `run_turn` recibía doce parámetros, casi todos funciones. Ahora recibe qué se pidió
(`TurnInput`) y un canal (`TurnChannel`) que sabe mandar el texto, la voz y las emociones a la
pantalla, tomar una foto y usar el navegador. El servidor y la consola tienen cada uno el suyo.
"""

from typing import Protocol

from pydantic import BaseModel

from services.agents.turn.intents import is_gesture
from services.schemas import (
    BrowseDoneEvent,
    BrowserAction,
    BrowserResultRequest,
    BrowseStartEvent,
    EmotionBlend,
    MoveEvent,
    PhotoResult,
    SearchDoneEvent,
    SearchStartEvent,
    VoiceCheck,
    WriteDoneEvent,
    WriteStartEvent,
)

# Avisos de lo que está haciendo Nova, o a dónde debe moverse su ventana.
ActivityEvent = (
    SearchStartEvent
    | SearchDoneEvent
    | WriteStartEvent
    | WriteDoneEvent
    | BrowseStartEvent
    | BrowseDoneEvent
    | MoveEvent
)


class TurnInput(BaseModel):
    """Lo que se pidió en un turno.

    Attributes:
        text: Mi mensaje, o la descripción de un gesto entre corchetes.
        camera_on: Si la cámara está encendida en este momento.
        spoken: Si lo dije en voz alta con el micrófono de la Mac.
        voice: Si la voz era la mía; `None` si no conoce mi voz o la frase fue muy corta.
        from_panel: Si le hablo desde el panel de la extensión, junto a mi página.
    """

    text: str
    camera_on: bool = False
    spoken: bool = False
    voice: VoiceCheck | None = None
    from_panel: bool = False

    @property
    def is_gesture(self) -> bool:
        """Si es un gesto que Nova vio, y no algo que yo dije o escribí."""
        return is_gesture(self.text)


class TurnChannel(Protocol):
    """Por dónde sale lo que produce un turno y cómo pide lo que necesita de afuera."""

    @property
    def can_browse(self) -> bool:
        """Si hay un navegador que Nova pueda usar en este turno."""
        ...

    async def token(self, text: str) -> None:
        """Muestra un fragmento de la respuesta.

        Args:
            text: Texto ya sin etiquetas.
        """
        ...

    async def audio(self, data: bytes) -> None:
        """Reproduce el audio de una oración, en orden.

        Args:
            data: El MP3 de la oración.
        """
        ...

    async def emotion(self, blend: EmotionBlend) -> None:
        """Muestra cómo se siente Nova.

        Args:
            blend: Mezcla de emociones.
        """
        ...

    async def photo(self, ignore_cooldown: bool = False) -> PhotoResult:
        """Toma una foto, respetando los límites de uso.

        Args:
            ignore_cooldown: Si no hace falta la espera entre fotos.

        Returns:
            La foto, o por qué no hubo.
        """
        ...

    async def activity(self, event: ActivityEvent) -> None:
        """Avisa que busca, escribe o navega, o a dónde moverse.

        Args:
            event: El aviso.
        """
        ...

    async def browse(self, action: BrowserAction) -> BrowserResultRequest:
        """Hace una acción en el navegador.

        Args:
            action: Qué hacer.

        Returns:
            Lo que pasó.
        """
        ...
