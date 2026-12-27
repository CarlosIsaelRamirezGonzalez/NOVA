"""El servidor de Nova: junta las piezas y reparte lo que llega de cada pantalla.

No sabe de aiohttp ni de FastAPI: recibe una conexión ya abierta y sus mensajes. La Mac lo monta en
`nova/server/mac_app.py`; la web, en `web/app.py`.
"""

import asyncio
from collections.abc import AsyncIterator

from aiohttp import ClientSession
from pydantic import ValidationError

from config import Config
from nova.server.bridge_pairing import load_or_create_token
from nova.server.browser import BrowserRemote
from nova.server.glances import Glances
from nova.server.greetings import Greeter
from nova.server.listening import VoiceInput
from nova.server.memory_sync import MemorySync
from nova.server.photos import DAILY_PHOTO_LIMIT, PhotoTaker
from nova.server.screens import ClientSocket, Screens, send, visible_history
from nova.server.setup import ambient_camera, build_agent, build_memory
from nova.server.texts import BUSY_MESSAGE, INVALID_MESSAGE, REPORT_FAILED_NOTE, REPORT_SENT_NOTE
from nova.server.turns import TurnRunner
from nova.server.voice_recognition import VoiceRecognition
from services.context.memory_store import MemoryStore
from services.context.photo_budget_service import PhotoBudgetService
from services.context.usage_service import UsageService
from services.http_client import create_anthropic_client, create_http_session
from services.schemas import (
    CLIENT_REQUEST,
    BrainRequest,
    BrowserResultRequest,
    CalmRequest,
    CapabilitiesEvent,
    ChatRequestMessage,
    EmailDoneEvent,
    EmotionEvent,
    ErrorEvent,
    ForgetFaceRequest,
    ForgetMemoryRequest,
    ForgetVisualRequest,
    GestureRequest,
    HistoryEvent,
    InterruptRequest,
    ListenRequest,
    MicGateRequest,
    PhotoResponse,
    RecallEvent,
    ServerFeatures,
    UsageRequest,
    VisualProfileEvent,
    VisualProfileRequest,
)

# Una petición que llega de una pantalla, ya validada.
ClientRequest = (
    ChatRequestMessage
    | CalmRequest
    | PhotoResponse
    | InterruptRequest
    | GestureRequest
    | BrainRequest
    | UsageRequest
    | ListenRequest
    | MicGateRequest
    | ForgetMemoryRequest
    | VisualProfileRequest
    | ForgetVisualRequest
    | ForgetFaceRequest
    | BrowserResultRequest
)


class NovaServer:
    """Atiende las pantallas conectadas y ejecuta los turnos de conversación."""

    def __init__(self, config: Config, features: ServerFeatures | None = None) -> None:
        """Arma las piezas; la conversación se comparte entre pantallas.

        Args:
            config: Configuración validada de Nova.
            features: Piezas que se encienden; por omisión, todas las de la Mac.
        """
        self.features = features or ServerFeatures()
        self.store = MemoryStore(config.active_memory_path, sync=config.sync_settings)
        self.anthropic = create_anthropic_client(config.anthropic_api_key)
        self.usage = UsageService(self.store)
        self.agent = build_agent(config, self.features, self.store, self.anthropic, self.usage)
        self.memory = build_memory(config, self.features, self.store, self.agent)
        self.screens = Screens()
        self.session: ClientSession | None = None
        self.opening: asyncio.Task[None] | None = None
        self._broadcast_changes()
        self._build_turns(config)
        # Apagado, Nova no compara voces y le responde a quien le hable.
        self.recognition = VoiceRecognition(self.agent.voices, config.nova_voice_gate, self.agent, self.turns)
        self.voice_input: VoiceInput | None = None
        self.glances: Glances | None = None
        if self.features.microphone:
            self._build_microphone(config)

    def _broadcast_changes(self) -> None:
        """Hace que lo que cambia en la memoria y los reportes que terminan se vean en todas las pantallas."""
        self.memory.on_change = self.screens.broadcast
        self.memory.on_recall = self._broadcast_recall
        self.memory.on_forget = self._broadcast_history
        if self.agent.reports:
            self.agent.reports.on_done = self._report_done

    def _build_turns(self, config: Config) -> None:
        """Arma lo que usan los turnos: fotos, navegador, saludos y sincronización.

        Args:
            config: Configuración de Nova.
        """
        # El conteo va junto a la memoria: en la web, la carpeta del código es de solo lectura.
        data_folder = config.active_memory_path.parent
        self.photos = PhotoTaker(PhotoBudgetService(data_folder / "photo_usage.json", daily_limit=DAILY_PHOTO_LIMIT))
        # El puente con Chrome solo existe en la Mac; su código vive junto a la memoria local.
        pairing = None if self.features.serverless else load_or_create_token(data_folder)
        self.browser = BrowserRemote(pairing)
        # Cada saludo se genera una vez y se guarda: después ya no gasta créditos de voz.
        greeter = Greeter(self.agent.tts, config.elevenlabs_voice_id or "default", data_folder / "greetings")
        self.sync = MemorySync(self.store, self.memory, self.agent.reports)
        # En la web cada turno sube lo suyo: una instancia dormida no llegaría a la subida periódica.
        after_turn = self.sync.soon if self.features.serverless else None
        self.turns = TurnRunner(
            self.agent, self.screens, self.photos, self.browser, greeter, lambda: self.session, after_turn
        )

    def _build_microphone(self, config: Config) -> None:
        """Arma el micrófono de la Mac y, si están encendidos, los vistazos por su cuenta.

        Args:
            config: Configuración de Nova.
        """
        ambient = ambient_camera(config, self.features)
        self.voice_input = VoiceInput(
            config.wake_model_path,
            config.whisper_model_path,
            self.screens,
            self.turns,
            self.recognition,
            self.agent,
            config.models_path / "sound" if ambient else None,
        )
        if ambient:
            self.glances = Glances(
                self.agent, self.voice_input, self.turns, self.photos, self.recognition, config.nova_glance_minutes
            )

    async def start(self) -> None:
        """Abre la sesión HTTP y arranca lo que trabaja en segundo plano."""
        self.session = create_http_session()
        if self.voice_input:
            self.voice_input.start()
        # Los modelos tardan en cargar: se hace aparte para no retrasar el arranque.
        self.opening = asyncio.create_task(self.memory.open())
        self.recognition.start()
        if self.glances:
            self.glances.start()
        if not self.features.serverless:
            self.sync.start()

    async def stop(self) -> None:
        """Termina lo pendiente, sube la memoria y cierra las conexiones."""
        if self.glances:
            await self.glances.stop()
        if self.voice_input:
            await self.voice_input.stop()
        await self.sync.stop()
        if self.opening:
            await self.opening
        await self.flush()
        await self.memory.close()
        await asyncio.to_thread(self.store.sync, True)
        if self.session:
            await self.session.close()
        await self.anthropic.close()

    async def flush(self) -> None:
        """Espera a que se formen los recuerdos y los reportes pendientes, y sube todo a la nube.

        La web lo llama al cerrarse cada conexión: después, la instancia puede congelarse.
        """
        await self.sync.flush()

    async def serve(self, socket: ClientSocket, messages: AsyncIterator[str]) -> None:
        """Atiende los mensajes de una pantalla hasta que se desconecta.

        Args:
            socket: Conexión ya aceptada, de aiohttp o de FastAPI.
            messages: Texto de cada mensaje que llega por esa conexión.
        """
        # Otra instancia pudo guardar algo mientras esta dormía.
        if self.features.serverless and await asyncio.to_thread(self.store.pull):
            self.agent.conversation.reload()
        self.screens.add(socket)
        await send(
            socket,
            CapabilitiesEvent(
                microphone=self.voice_input is not None,
                desktop=self.agent.writer is not None,
                faces=self.agent.faces is not None,
            ),
        )
        await send(socket, HistoryEvent(messages=visible_history(self.store)))
        await send(socket, EmotionEvent(components=self.agent.emotional_state.current().components))

        turn: asyncio.Task[None] | None = None
        try:
            async for data in messages:
                try:
                    request: ClientRequest = CLIENT_REQUEST.validate_json(data)
                except ValidationError:
                    await send(socket, ErrorEvent(message=INVALID_MESSAGE))
                    continue

                if await self._serve_anytime(socket, request, turn):
                    continue

                # El resto de peticiones requiere que no haya otro turno en curso.
                if self.turns.busy:
                    # Un gesto no es un mensaje: si Nova está ocupada, simplemente no reacciona.
                    if not isinstance(request, GestureRequest):
                        await send(socket, ErrorEvent(message=BUSY_MESSAGE))
                    continue

                # El turno corre aparte para seguir detectando si la pantalla se desconecta.
                if started := await self._start_turn(socket, request):
                    turn = started
                    await asyncio.sleep(0)
        finally:
            self.screens.remove(socket)
            if self.voice_input:
                await self.voice_input.screen_closed(socket)
            # Si el usuario se fue a mitad de respuesta, no se sigue gastando en la API.
            if turn and not turn.done():
                turn.cancel()
                await asyncio.gather(turn, return_exceptions=True)

    async def _serve_anytime(
        self, socket: ClientSocket, request: ClientRequest, turn: asyncio.Task[None] | None
    ) -> bool:
        """Atiende lo que no depende de la conversación, aunque Nova esté respondiendo.

        Args:
            socket: Pantalla que lo pidió.
            request: La petición.
            turn: Turno en curso de esta pantalla, por si hay que interrumpirlo.

        Returns:
            Si la petición era de este tipo y ya se atendió. Ejemplo: `False` con un mensaje de
            chat, que necesita a Nova libre.
        """
        match request:
            case BrainRequest():
                await send(socket, await self.memory.build_brain())
            case UsageRequest():
                quota = await self.agent.tts.quota(self.session)
                await send(socket, self.usage.report(quota))
            case VisualProfileRequest():
                await send(socket, self._visual_report())
            case ListenRequest(enabled=enabled):
                # Sin micrófono en el servidor, la interfaz usa el dictado del navegador.
                if self.voice_input:
                    await self.voice_input.set_listening(socket, enabled)
            case MicGateRequest(open=is_open, camera_on=camera_on):
                if self.voice_input:
                    self.voice_input.set_gate(socket, is_open, camera_on)
            case ForgetFaceRequest():
                if self.agent.faces:
                    self.agent.faces.forget()
                await send(socket, self._visual_report())
            case ForgetVisualRequest(observation_id=observation_id):
                self.store.delete_visual_observations(observation_id)
                await send(socket, self._visual_report())
                await asyncio.to_thread(self.store.sync, True)
            case ForgetMemoryRequest(memory_id=memory_id):
                await self.memory.forget_by_id(memory_id)
                self.agent.conversation.reload()
                await self._broadcast_history()
                await asyncio.to_thread(self.store.sync, True)
            # La foto y lo que hizo el navegador se atienden en pleno turno: ese turno los espera.
            case PhotoResponse():
                self.photos.resolve(request)
            case BrowserResultRequest():
                self.browser.resolve(request)
            # Interrumpir también se atiende en pleno turno: precisamente lo detiene.
            case InterruptRequest():
                voice_turn = self.voice_input.voice_turn if self.voice_input else None
                await self.turns.interrupt(socket, turn if turn and not turn.done() else voice_turn)
            case _:
                return False
        return True

    async def _start_turn(self, socket: ClientSocket, request: ClientRequest) -> asyncio.Task[None] | None:
        """Atiende lo que necesita a Nova libre: un mensaje, un gesto o calmarla.

        Args:
            socket: Pantalla que lo pidió.
            request: La petición.

        Returns:
            El turno que empezó, o `None` si no hizo falta uno.
        """
        match request:
            case GestureRequest(name=gesture):
                if self.turns.gesture_allowed(gesture):
                    return asyncio.create_task(self.turns.react_to_gesture(socket, gesture))
            # Calmar es inmediato: borra el ánimo y lo confirma a la pantalla.
            case CalmRequest():
                self.agent.calm()
                print("[Emotion] calmed by user", flush=True)
                await send(socket, EmotionEvent(components=[]))
            case ChatRequestMessage(text=text, camera_on=camera_on, browser_on=browser_on):
                return asyncio.create_task(self.turns.run(socket, text, camera_on, browser_on=browser_on))
        return None

    def _visual_report(self) -> VisualProfileEvent:
        """Junta lo que muestra la vista "Cómo te ve".

        Returns:
            Las costumbres, las observaciones y si ya aprendió mi cara.
        """
        report = self.agent.visual.report()
        report.face_enrolled = bool(self.agent.faces and self.agent.faces.is_enrolled)
        return report

    async def _broadcast_recall(self, memory_ids: list[int]) -> None:
        """Avisa a las pantallas abiertas qué recuerdos acaba de recuperar Nova.

        Args:
            memory_ids: Recuerdos recuperados. Ejemplo: `[1842, 1790, 1655]`.
        """
        await self.screens.broadcast(RecallEvent(memory_ids=memory_ids))

    async def _broadcast_history(self) -> None:
        """Sustituye el chat en todas las pantallas, tras borrar mensajes de la memoria."""
        await self.screens.broadcast(HistoryEvent(messages=visible_history(self.store), replace=True))

    async def _report_done(self, event: EmailDoneEvent) -> None:
        """Avisa en todas las pantallas cómo terminó un reporte, y se lo hace saber a Nova.

        Args:
            event: Resultado del reporte.
        """
        note = REPORT_SENT_NOTE.format(subject=event.subject) if event.sent else REPORT_FAILED_NOTE
        self.agent.conversation.add_system_note(note)
        await self.screens.broadcast(event)
