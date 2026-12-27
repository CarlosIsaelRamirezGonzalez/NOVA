"""Piezas para probar el servidor de Nova sin red: pantallas falsas, y Claude y ElevenLabs con guion.

Las pruebas hablan con `NovaServer` como lo hace la interfaz: mandan mensajes por una pantalla y
revisan qué eventos y audios salen. No tocan métodos internos, para que sigan valiendo aunque el
servidor se reorganice por dentro.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from config import Config
from server import NovaServer
from services.schemas import (
    ChatRequest,
    ExtractionResult,
    ForgetDecision,
    ServerFeatures,
    VoiceQuota,
)

# Ninguna espera de una prueba debería tardar más que esto.
WAIT_SECONDS = 3.0


class SentEvent(BaseModel):
    """Lo que el servidor mandó a una pantalla: un evento JSON o el audio de una frase.

    Attributes:
        type: Tipo del evento; `audio` si fue binario.
    """

    model_config = ConfigDict(extra="allow")

    type: str


class Hold:
    """Pausa dentro de una respuesta del guion: Claude se queda "escribiendo" hasta soltarla."""

    def __init__(self) -> None:
        """Prepara la pausa cerrada."""
        self.reached = asyncio.Event()
        self.released = asyncio.Event()
        self.cancelled = False

    def release(self) -> None:
        """Deja que la respuesta siga."""
        self.released.set()


class FakeClaude:
    """Claude con guion: cada respuesta de conversación consume la siguiente del guion.

    Attributes:
        replies: Respuestas pendientes; cada una es una lista de fragmentos de texto o pausas.
        requests: Peticiones de conversación recibidas, en orden.
    """

    DEFAULT_REPLY = "[[neutral]] Va."

    def __init__(self) -> None:
        """Empieza sin guion."""
        self.replies: list[list[str | Hold | Exception]] = []
        self.requests: list[ChatRequest] = []
        self.completions: list[ChatRequest] = []

    def script(self, *parts: str | Hold | Exception) -> None:
        """Agrega la siguiente respuesta.

        Args:
            parts: Fragmentos en el orden en que llegan; una `Hold` pausa ahí y una excepción
                simula que la API falló en ese punto.
        """
        self.replies.append(list(parts))

    async def stream_response(self, request: ChatRequest) -> AsyncIterator[str]:
        """Entrega la siguiente respuesta del guion por fragmentos.

        Args:
            request: Petición que armó Nova.

        Yields:
            Cada fragmento de texto.
        """
        self.requests.append(request)
        parts = self.replies.pop(0) if self.replies else [self.DEFAULT_REPLY]
        for part in parts:
            if isinstance(part, Exception):
                raise part
            if isinstance(part, Hold):
                part.reached.set()
                try:
                    await part.released.wait()
                except asyncio.CancelledError:
                    part.cancelled = True
                    raise
                continue
            yield part

    async def complete(self, request: ChatRequest) -> str:
        """Responde las llamadas de fondo con el formato que piden, sin guardar ni borrar nada.

        Args:
            request: Petición de fondo, con el esquema que espera de vuelta.

        Returns:
            Una respuesta válida y vacía para ese esquema. Ejemplo: `'{"memories":[]}'`.
        """
        self.completions.append(request)
        if request.output_schema == ForgetDecision.model_json_schema():
            return ForgetDecision(memory_ids=[], search_terms=[]).model_dump_json()
        return ExtractionResult(memories=[]).model_dump_json()


class FakeVoice:
    """ElevenLabs simulado: el "audio" es el texto con una marca, para saber qué frase fue."""

    def __init__(self) -> None:
        """Empieza sin frases."""
        self.spoken: list[str] = []

    async def text_to_audio(self, session: object, text: str, index: int) -> bytes:
        """Convierte una frase en un audio falso.

        Args:
            session: Sesión HTTP; no se usa.
            text: Frase. Ejemplo: `"Ya voy."`.
            index: Posición en la respuesta. Ejemplo: `0` para la primera frase.

        Returns:
            El audio falso. Ejemplo: `b"MP3:Ya voy."`.
        """
        self.spoken.append(text)
        return f"MP3:{text}".encode()

    async def quota(self, session: object) -> VoiceQuota | None:
        """No hay plan de voz que consultar.

        Args:
            session: Sesión HTTP; no se usa.

        Returns:
            Siempre `None`.
        """
        return None


class Screen:
    """Una pantalla de la interfaz: manda mensajes y junta todo lo que le llega."""

    def __init__(self) -> None:
        """Abre la pantalla sin mensajes."""
        self.inbox: asyncio.Queue[str | None] = asyncio.Queue()
        self.received: list[SentEvent] = []
        self.audio: list[bytes] = []
        self.closed = False
        self.task: asyncio.Task[None] | None = None

    async def send_str(self, data: str) -> None:
        """Recibe un evento del servidor.

        Args:
            data: Evento en JSON. Ejemplo: `'{"type":"token","text":"Hola"}'`.
        """
        self.received.append(SentEvent.model_validate_json(data))

    async def send_bytes(self, data: bytes) -> None:
        """Recibe el audio de una frase.

        Args:
            data: Audio. Ejemplo: `b"MP3:Ya voy."`.
        """
        self.audio.append(data)
        self.received.append(SentEvent(type="audio", text=data.decode()))

    async def messages(self) -> AsyncIterator[str]:
        """Entrega al servidor lo que manda la pantalla, hasta que se cierra.

        Yields:
            Cada mensaje en JSON.
        """
        while (data := await self.inbox.get()) is not None:
            yield data

    def send(self, message: BaseModel | str) -> None:
        """Manda un mensaje al servidor.

        Args:
            message: Petición validada, o texto crudo para probar mensajes inválidos.
        """
        self.inbox.put_nowait(message if isinstance(message, str) else message.model_dump_json())

    def close(self) -> None:
        """Cierra la pantalla, como al cerrar la pestaña."""
        self.closed = True
        self.inbox.put_nowait(None)

    def of_type(self, kind: str) -> list[SentEvent]:
        """Filtra lo recibido por tipo.

        Args:
            kind: Tipo de evento. Ejemplo: `"token"`.

        Returns:
            Los eventos de ese tipo, en orden.
        """
        return [event for event in self.received if event.type == kind]

    def kinds(self) -> list[str]:
        """Los tipos recibidos, en orden, sin el cerebro.

        El cerebro llega a todas las pantallas cuando la memoria termina de abrirse, en un momento
        que no depende de la conversación.

        Returns:
            Los tipos de evento. Ejemplo:
            `["capabilities", "history", "emotion", "emotion", "token", "audio", "done"]`.
        """
        return [event.type for event in self.received if event.type != "brain"]

    def text(self) -> str:
        """Junta el texto de la respuesta, como lo muestra el chat.

        Returns:
            Los `token` recibidos, unidos. Ejemplo: `" Hola, ¿cómo estás?"`.
        """
        return "".join(event.text for event in self.of_type("token"))

    async def wait_for(self, kind: str, count: int = 1) -> SentEvent:
        """Espera a que llegue cierto número de eventos de un tipo.

        Args:
            kind: Tipo de evento. Ejemplo: `"done"`.
            count: Cuántos deben haber llegado. Ejemplo: `2`.

        Returns:
            El último de ellos.
        """
        await wait_until(lambda: len(self.of_type(kind)) >= count, f"{count} × {kind}")
        return self.of_type(kind)[count - 1]


async def wait_until(condition: Callable[[], bool], what: str) -> None:
    """Espera a que algo se cumpla, sin colgar la prueba.

    Args:
        condition: Lo que debe cumplirse.
        what: Qué se esperaba, para el mensaje de error. Ejemplo: `"2 × done"`.

    Raises:
        AssertionError: Si no se cumplió a tiempo.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + WAIT_SECONDS
    while not condition():
        if loop.time() > deadline:
            raise AssertionError(f"No llegó a tiempo: {what}")
        await asyncio.sleep(0.01)


def make_config(tmp_path: Path, gmail_address: str = "", gmail_app_password: str = "") -> Config:
    """Configuración aislada: memoria temporal, sin nube y sin leer el `.env`.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_photo_requested_by_claude0")`.
        gmail_address: Cuenta de correo, para probar los reportes; vacía, no hay reportes.
            Ejemplo: `"nova@example.com"`.
        gmail_app_password: Su contraseña de aplicación. Ejemplo: `"test"`.

    Returns:
        La configuración.
    """
    return Config(
        _env_file=None,
        anthropic_api_key="test-key",
        elevenlabs_api_key="test-key",
        turso_database_url="",
        turso_auth_token="",
        memory_path=tmp_path / "nova.db",
        synced_memory_path=tmp_path / "nova_synced.db",
        vector_path=tmp_path / "qdrant",
        vault_path=tmp_path / "obsidian",
        gmail_address=gmail_address,
        gmail_app_password=gmail_app_password,
        nova_voice_gate=False,
        nova_ambient_camera=False,
    )


# Como la versión web: sin piezas que necesiten la Mac.
WEB_FEATURES = ServerFeatures(microphone=False, desktop=False, faces=False, semantic_search=False, vault=False)


Connect = Callable[[], Awaitable[Screen]]


async def start_server(server: NovaServer) -> AsyncIterator[tuple[NovaServer, Connect]]:
    """Arranca un servidor, da una forma de abrir pantallas y al final cierra todo.

    Args:
        server: Servidor ya construido.

    Yields:
        El servidor y la función que abre una pantalla nueva.
    """
    await server.start()
    screens: list[Screen] = []

    async def connect() -> Screen:
        """Abre una pantalla y espera el estado inicial.

        Returns:
            La pantalla, ya conectada.
        """
        screen = Screen()
        screen.task = asyncio.create_task(server.serve(screen, screen.messages()))
        screens.append(screen)
        # Lo último del saludo inicial es el ánimo actual.
        await screen.wait_for("emotion")
        return screen

    yield server, connect
    for screen in screens:
        if not screen.closed:
            screen.close()
    await asyncio.gather(*(screen.task for screen in screens if screen.task), return_exceptions=True)
    await server.stop()


class FakeListening:
    """Micrófono falso: registra lo que le pide el servidor y deja simular lo que se oye."""

    instances: list["FakeListening"] = []

    def __init__(self, wake_model_path: Path, whisper_model_path: Path, on_state, on_text, on_wake) -> None:
        """Guarda las funciones con las que avisaría el micrófono real.

        Args:
            wake_model_path: No se usa. Ejemplo:
                `Path(".../Nova/data/models/vosk-model-small-es-0.42")`.
            whisper_model_path: No se usa. Ejemplo:
                `Path(".../Nova/data/models/whisper/ggml-small.bin")`.
            on_state: Avisa un cambio de estado.
            on_text: Avisa una petición transcrita.
            on_wake: Avisa que la llamaron.
        """
        self.on_state = on_state
        self.on_text = on_text
        self.on_wake = on_wake
        self.calls: list[str] = []
        self.sounds = None
        FakeListening.instances.append(self)

    def start(self) -> None:
        """Simula encender el micrófono."""
        self.calls.append("start")

    def stop(self) -> None:
        """Simula apagarlo."""
        self.calls.append("stop")

    def set_gate(self, is_open: bool) -> None:
        """Simula abrir o cerrar el paso del audio.

        Args:
            is_open: Si se puede escuchar. Ejemplo: `False` mientras Nova habla.
        """
        self.calls.append(f"gate:{is_open}")

    def start_conversation(self) -> None:
        """Simula seguir oyendo sin volver a decir "Nova"."""
        self.calls.append("start_conversation")

    def end_conversation(self) -> None:
        """Simula terminar la plática."""
        self.calls.append("end_conversation")
