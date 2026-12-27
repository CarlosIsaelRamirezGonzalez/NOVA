"""El orquestador de Nova: guarda sus servicios y lo que dura más que un turno, y corre cada turno.

Cada mensaje lo responde un `TurnRun` (`services/agents/turn/run.py`). Las demás piezas viven en
`services/agents/turn/`: qué se reconoce en código (`intents`), qué herramientas se ofrecen
(`tools`), las notas para el modelo (`notes`), la respuesta en streaming (`streaming`), la voz
(`speech`) y lo que hace cada herramienta (`tool_steps`).
"""

import asyncio
import traceback
from typing import TYPE_CHECKING

from aiohttp import ClientSession

from services.agents.browser_service import BrowserAgent
from services.agents.llms_service import LLMService
from services.agents.turn.channel import TurnChannel, TurnInput
from services.agents.turn.gestures import GESTURES
from services.agents.turn.notes import CALMED_NOTE, CUT_OFF_NOTE
from services.agents.turn.run import TurnRun
from services.agents.turn.speech import SpeechPipeline
from services.agents.turn.streaming import ReplyStreamer
from services.agents.web_search_service import WebSearchService
from services.chunk.emotion_filter import strip_tags
from services.context.conversation_service import ConversationService
from services.context.emotional_state_service import EmotionalStateService
from services.context.interruption_service import InterruptionService
from services.context.memory_service import MemoryService
from services.context.memory_store import MemoryStore
from services.context.visual_memory_service import VisualMemoryService
from services.schemas import EmotionBlend, FaceCheck, Gesture, PhotoResult
from services.voice.tts_service import TTSService

# Escribir en otra app y reconocer caras solo existen en la Mac: sus librerías no se cargan en la web.
if TYPE_CHECKING:
    from services.agents.report_service import ReportService
    from services.agents.writing_service import DesktopWriter
    from services.context.face_identity_service import FaceIdentityService
    from services.context.surroundings_service import SurroundingsService
    from services.context.voice_identity_service import VoiceIdentityService

DEFAULT_MODEL = "claude-haiku-5-5"
# Lo que el reporte puede ver de la plática: lo reciente, sin notas ni etiquetas.
EMAIL_CONTEXT_MESSAGES = 12


class AgentManager:
    """Coordina los servicios que intervienen en cada turno."""

    def __init__(
        self,
        conversation: ConversationService,
        llm: LLMService,
        tts: TTSService,
        model: str = DEFAULT_MODEL,
        store: MemoryStore | None = None,
    ) -> None:
        """Guarda los servicios; las herramientas se conectan después, según dónde corre Nova.

        Args:
            conversation: Historial de la conversación.
            llm: Cliente de la API de chat.
            tts: Cliente de la API de voz.
            model: Identificador del modelo de lenguaje. Ejemplo: `"claude-haiku-5-5"`.
            store: Memoria persistente; sin ella, el ánimo se pierde al cerrar.
        """
        self.conversation = conversation
        self.llm = llm
        self.tts = tts
        self.model = model
        self.store = store
        self.emotional_state = EmotionalStateService(store=store)
        self.interruptions = InterruptionService()
        self.streamer = ReplyStreamer(llm, self.emotional_state)
        # Lo que Nova va diciendo en el turno en curso, por si la interrumpo.
        self.is_interrupting = False
        self.partial_reply = ""
        self.said_goodbye = False
        # Las herramientas se conectan según dónde corre Nova (`nova/server/setup.py`).
        self.memory: MemoryService | None = None
        self.web_search: WebSearchService | None = None
        self.writer: "DesktopWriter | None" = None
        self.visual: VisualMemoryService | None = None
        self.faces: "FaceIdentityService | None" = None
        self.voices: "VoiceIdentityService | None" = None
        self.reports: "ReportService | None" = None
        self.surroundings: "SurroundingsService | None" = None
        self.browser: BrowserAgent | None = None

    def calm(self) -> None:
        """Calma a Nova y se lo hace saber al modelo.

        Sin la nota, el historial llevaría al modelo a seguir respondiendo alterada.
        """
        self.emotional_state.calm()
        self.interruptions.clear()
        self.conversation.add_system_note(CALMED_NOTE)

    def react_to_gesture(self, gesture: Gesture) -> EmotionBlend:
        """Aplica la reacción emocional inmediata a un gesto.

        Args:
            gesture: Gesto detectado.

        Returns:
            El estado emocional resultante.
        """
        components = next(items for name, _, items, _ in GESTURES if name == gesture)
        return self.emotional_state.intensify(EmotionBlend(components=list(components)))

    def interrupt(self, turn_is_running: bool) -> EmotionBlend:
        """Registra una interrupción y calcula cómo le afecta a Nova.

        Quien llama debe cancelar el turno en curso después de esto.

        Args:
            turn_is_running: Si el modelo seguía respondiendo. Si no, Nova ya terminó de escribir,
                pero su voz aún estaba sonando en la pantalla. Ejemplo: `True`.

        Returns:
            El estado emocional resultante.
        """
        if turn_is_running:
            self.is_interrupting = True
        else:
            self.conversation.add_system_note(CUT_OFF_NOTE)
        return self.emotional_state.intensify(self.interruptions.record())

    async def run_turn(self, session: ClientSession, turn: TurnInput, channel: TurnChannel) -> str:
        """Ejecuta un turno y entrega texto y audio mientras el modelo sigue escribiendo.

        Si Claude pide una herramienta, se ejecuta y responde otra vez con el resultado. Solo se
        permite una por turno.

        Args:
            session: Sesión HTTP compartida.
            turn: Lo que se pidió.
            channel: Por dónde sale lo que produce el turno.

        Returns:
            La última respuesta completa, incluidas las etiquetas de emoción; vacía si pedí olvidar.
            Ejemplo: `"[[happy]] ¡Claro que sí! Ahorita te lo busco."`.

        Raises:
            RuntimeError: Si la API de chat responde con un error.
        """
        run = TurnRun(self, turn, channel)
        request, permissions, context = await run.begin()
        speech = SpeechPipeline(session, self.tts, channel.audio)
        try:
            answer = await run.answer(request, permissions, context, speech)
            await speech.finish()
        except BaseException:
            run.after_failure()
            raise
        finally:
            await speech.close()
        if answer is None:
            return ""
        run.keep(answer)
        return answer.reply.raw_text

    def recent_conversation(self) -> str:
        """Junta lo reciente de la plática para el reporte, sin notas internas ni etiquetas.

        Returns:
            Un mensaje por línea, con quién lo dijo. Ejemplo:
            `"Carlos: ¿Qué tal tu día?\\nNova:
 ¡Muy bien! Estuve pensando en tu proyecto."`.

        """
        lines = [
            f"{'Carlos' if message.role == 'user' else 'Nova'}: {strip_tags(message.content)}"
            for message in self.conversation.messages[-EMAIL_CONTEXT_MESSAGES:]
            if message.role in ("user", "assistant") and isinstance(message.content, str)
        ]
        return "\n".join(line for line in lines if not line.endswith(": "))

    async def check_face(self, photo: PhotoResult) -> FaceCheck | None:
        """Me busca en una foto, en otro hilo para no trabar a Nova.

        Un fallo aquí no debe arruinar la respuesta: simplemente no se sabe quién es.

        Args:
            photo: Resultado de la cámara.

        Returns:
            A quién reconoció, o `None` si no aplica.
        """
        if not self.faces or not photo.data_url:
            return None
        try:
            return await asyncio.to_thread(self.faces.check, photo.data_url)
        except Exception:
            traceback.print_exc()
            return None
