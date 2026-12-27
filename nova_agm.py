"""Versión de consola de Nova: se escribe por teclado y responde por los altavoces."""

import asyncio

from audio_manager import AudioManager
from config import Config
from nova.prompts.nova_prompts import NOVA_SYSTEM_PROMPT
from services.agents.agm import AgentManager
from services.agents.llms_service import LLMService
from services.agents.turn.channel import ActivityEvent, TurnInput
from services.context.conversation_service import ConversationService
from services.http_client import create_anthropic_client, create_http_session
from services.schemas import BrowserAction, BrowserResultRequest, EmotionBlend, PhotoResult
from services.voice.tts_service import TTSService

NO_BROWSER = "There is no browser in the console version."


class ConsoleChannel:
    """El canal de un turno en la consola: texto en la terminal y voz por los altavoces.

    No hay personaje, cámara, ventana ni navegador: lo que dependa de ellos simplemente no pasa.
    """

    def __init__(self, audio: AudioManager) -> None:
        """Prepara la salida.

        Args:
            audio: Reproduce la voz.
        """
        self.player = audio

    @property
    def can_browse(self) -> bool:
        """Indica que la consola no tiene navegador.

        Returns:
            Siempre `False`. Ejemplo: `False`.
        """
        return False

    async def token(self, text: str) -> None:
        """Muestra un fragmento de la respuesta en cuanto llega.

        Args:
            text: Texto recibido. Ejemplo: `"Claro, "`.
        """
        print(text, end="", flush=True)

    async def audio(self, data: bytes) -> None:
        """Reproduce una oración y espera a que termine.

        Args:
            data: El MP3. Ejemplo: `b"\\xff\\xf3\\xc4\\x00..."`.
        """
        await self.player.play(data)

    async def emotion(self, blend: EmotionBlend) -> None:
        """Descarta las emociones, porque la consola no tiene personaje.

        Args:
            blend: Mezcla de emociones recibida.
        """

    async def photo(self, ignore_cooldown: bool = False) -> PhotoResult:
        """Responde que no hay cámara, porque la consola no tiene acceso a ella.

        Args:
            ignore_cooldown: No aplica. Ejemplo: `False`.

        Returns:
            El resultado sin foto.
        """
        return PhotoResult(status="camera_off")

    async def activity(self, event: ActivityEvent) -> None:
        """Descarta los avisos de actividad, porque la consola no los muestra.

        Args:
            event: Aviso recibido.
        """

    async def browse(self, action: BrowserAction) -> BrowserResultRequest:
        """Responde que no hay navegador.

        Args:
            action: Acción pedida.

        Returns:
            Un fallo.
        """
        return BrowserResultRequest(request_id="", ok=False, text=NO_BROWSER)


async def main() -> None:
    """Conversa con Nova hasta que se cierre la entrada o se pulse Ctrl+C."""
    # Prepara los servicios que componen un turno de conversación.
    config = Config()
    channel = ConsoleChannel(AudioManager())
    agent = AgentManager(
        ConversationService(NOVA_SYSTEM_PROMPT),
        LLMService(create_anthropic_client(config.anthropic_api_key)),
        TTSService(config.elevenlabs_api_key, config.elevenlabs_voice_id),
    )

    async with create_http_session() as session:
        while True:
            # `input` bloquea, así que se ejecuta en otro hilo para no congelar el programa.
            try:
                text = (await asyncio.to_thread(input, "\nYou: ")).strip()
            except EOFError:
                return
            if not text:
                continue

            # Un fallo de red o de la API no debe terminar la conversación.
            print("NOVA: ", end="", flush=True)
            try:
                await agent.run_turn(session, TurnInput(text=text), channel)
            except Exception as error:
                print(f"\n[Error: {error}]")
            print()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
