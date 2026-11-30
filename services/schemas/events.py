"""Lo que el servidor le manda a la pantalla por el WebSocket."""
from typing import Literal

from pydantic import BaseModel, Field

from services.schemas.browser import (
    BrowseDoneEvent,
    BrowserActionEvent,
    BrowseStartEvent,
)
from services.schemas.common import Gesture, MovePlace
from services.schemas.emotions import EmotionComponent
from services.schemas.memory import Memory
from services.schemas.usage import UsageDay, UsageServiceTotal
from services.schemas.vision import VisualRecord, VisualTrend
from services.schemas.voice import VoiceQuota


class TokenEvent(BaseModel):
    """Fragmento de la respuesta de Nova para mostrar en pantalla.

    Attributes:
        type: Discriminador del evento.
        text: Texto del fragmento.
    """

    type: Literal["token"] = "token"
    text: str


class EmotionEvent(BaseModel):
    """Estado emocional actual de Nova.

    Attributes:
        type: Discriminador del evento.
        components: Emociones que debe mostrar el personaje; vacía significa calma.
    """

    type: Literal["emotion"] = "emotion"
    components: list[EmotionComponent]


class VisualProfileEvent(BaseModel):
    """Lo que muestra la vista de la memoria visual.

    Attributes:
        type: Discriminador del evento.
        trends: Costumbres con evidencia suficiente.
        observations: Observaciones, de la más nueva a la más antigua.
        min_observations: Cuántas se necesitan para hablar de una costumbre.
        face_enrolled: Si ya aprendió mi cara.
    """

    type: Literal["visual_profile"] = "visual_profile"
    trends: list[VisualTrend]
    observations: list[VisualRecord]
    min_observations: int
    face_enrolled: bool = False


class UsageEvent(BaseModel):
    """Todo lo que muestra la vista de gastos.

    Attributes:
        type: Discriminador del evento.
        today_usd: Gasto de hoy en Claude.
        month_usd: Gasto del mes en Claude.
        month_name: Mes del desglose, en formato `YYYY-MM`.
        days: Gasto de cada día reciente.
        services: Desglose del mes por servicio.
        voice: Créditos de voz, si se pudieron consultar.
    """

    type: Literal["usage"] = "usage"
    today_usd: float
    month_usd: float
    month_name: str
    days: list[UsageDay]
    services: list[UsageServiceTotal]
    voice: VoiceQuota | None = None


class ListenStateEvent(BaseModel):
    """En qué va la escucha del micrófono.

    Attributes:
        type: Discriminador del evento.
        state: Apagada, cargando, esperando que la llamen, oyendo, en plena conversación,
            transcribiendo o con error.
    """

    type: Literal["listen_state"] = "listen_state"
    state: Literal["off", "loading", "waiting", "hearing", "conversing", "transcribing", "error"]


class GreetingEvent(BaseModel):
    """Aviso de que Nova saluda porque la llamaron; empieza un turno y alza la mano.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["greeting"] = "greeting"


class HeardEvent(BaseModel):
    """Lo que le pedí con la voz; empieza un turno.

    Attributes:
        type: Discriminador del evento.
        text: Petición transcrita.
    """

    type: Literal["heard"] = "heard"
    text: str


class SearchStartEvent(BaseModel):
    """Aviso de que Nova empezó a buscar en internet.

    Attributes:
        type: Discriminador del evento.
        query: Qué está buscando.
    """

    type: Literal["search_start"] = "search_start"
    query: str


class MoveEvent(BaseModel):
    """Pedido para que la ventana flotante se mueva.

    Attributes:
        type: Discriminador del evento.
        place: A dónde ir.
    """

    type: Literal["move"] = "move"
    place: MovePlace


class WriteStartEvent(BaseModel):
    """Aviso de que Nova empezó a escribir en la app al frente.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["write_start"] = "write_start"


class EmailDoneEvent(BaseModel):
    """Aviso de que Nova terminó un reporte por correo, o de por qué no lo mandó.

    Attributes:
        type: Discriminador del evento.
        sent: Si el correo salió.
        subject: Asunto del correo.
        message: Lo que se muestra en el chat.
    """

    type: Literal["email_done"] = "email_done"
    sent: bool
    subject: str = ""
    message: str


class ProactiveEvent(BaseModel):
    """Aviso de que Nova va a hablar por su cuenta, sin que nadie le haya dicho nada.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["proactive"] = "proactive"


class WriteDoneEvent(BaseModel):
    """Aviso de que Nova dejó de escribir en la app al frente.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["write_done"] = "write_done"


class SearchDoneEvent(BaseModel):
    """Aviso de que Nova terminó de buscar en internet.

    Attributes:
        type: Discriminador del evento.
        sources: Enlaces de donde salió la información; vacía si la búsqueda falló.
    """

    type: Literal["search_done"] = "search_done"
    sources: list[str] = Field(default_factory=list)


class PhotoRequestEvent(BaseModel):
    """Petición al navegador para que tome una foto.

    Attributes:
        type: Discriminador del evento.
        request_id: Identificador que debe devolver la respuesta.
        remaining: Fotos disponibles hoy, contando esta.
        ambient: Si Nova mira por su cuenta; la foto no se pone en el chat.
    """

    type: Literal["photo_request"] = "photo_request"
    request_id: str
    remaining: int
    ambient: bool = False


class GestureReactionEvent(BaseModel):
    """Aviso de que Nova empezó a reaccionar a un gesto, sin mensaje de por medio.

    Attributes:
        type: Discriminador del evento.
        gesture: Gesto al que reacciona.
    """

    type: Literal["gesture_reaction"] = "gesture_reaction"
    gesture: Gesture


class BrainLink(BaseModel):
    """Conexión entre dos recuerdos con significado parecido.

    Attributes:
        source: Identificador de un recuerdo.
        target: Identificador del otro recuerdo.
        strength: Qué tanto se parecen, de 0 a 1 aproximadamente.
    """

    source: int
    target: int
    strength: float


class BrainEvent(BaseModel):
    """Todo lo que muestra la vista del cerebro de Nova.

    Attributes:
        type: Discriminador del evento.
        memories: Recuerdos vigentes.
        links: Conexiones entre recuerdos.
        mood: Lo que siente Nova ahora.
    """

    type: Literal["brain"] = "brain"
    memories: list[Memory]
    links: list[BrainLink]
    mood: list[EmotionComponent]


class RecallEvent(BaseModel):
    """Aviso de qué recuerdos vinieron a la mente de Nova en este turno.

    Attributes:
        type: Discriminador del evento.
        memory_ids: Recuerdos que recuperó.
    """

    type: Literal["recall"] = "recall"
    memory_ids: list[int]


class HistoryMessage(BaseModel):
    """Un mensaje anterior para mostrar en el chat.

    Attributes:
        role: Quién lo escribió.
        text: Texto ya listo para mostrarse.
    """

    role: Literal["user", "assistant"]
    text: str


class HistoryEvent(BaseModel):
    """Conversación anterior, que se envía al navegador al conectarse.

    Attributes:
        type: Discriminador del evento.
        messages: Mensajes del más antiguo al más reciente.
        replace: Si debe sustituir lo que hay en pantalla, por ejemplo tras olvidar algo.
    """

    type: Literal["history"] = "history"
    messages: list[HistoryMessage]
    replace: bool = False


class InterruptedEvent(BaseModel):
    """Confirmación de que el turno se detuvo; lo que llegue después ya es de otro turno.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["interrupted"] = "interrupted"


class DoneEvent(BaseModel):
    """Aviso de que el turno terminó correctamente.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["done"] = "done"


class ErrorEvent(BaseModel):
    """Error que se le muestra al usuario.

    Attributes:
        type: Discriminador del evento.
        message: Texto del error, en español porque aparece en la interfaz.
    """

    type: Literal["error"] = "error"
    message: str


class CapabilitiesEvent(BaseModel):
    """Qué puede hacer el servidor al que se conectó la interfaz.

    La versión web no tiene micrófono propio, ni escritorio, ni modelo de caras: la interfaz
    oculta lo que no aplica en lugar de mostrar botones que fallarían.

    Attributes:
        type: Discriminador del evento.
        microphone: Si el servidor escucha "Oye Nova" con su propio micrófono.
        desktop: Si puede escribir en otras apps y moverse por el escritorio.
        faces: Si puede aprender y reconocer la cara de Carlos.
    """

    type: Literal["capabilities"] = "capabilities"
    microphone: bool
    desktop: bool
    faces: bool


ServerEvent = (
    CapabilitiesEvent
    | ProactiveEvent
    | EmailDoneEvent
    | TokenEvent
    | BrainEvent
    | RecallEvent
    | HistoryEvent
    | EmotionEvent
    | PhotoRequestEvent
    | UsageEvent
    | ListenStateEvent
    | HeardEvent
    | GreetingEvent
    | SearchStartEvent
    | SearchDoneEvent
    | MoveEvent
    | VisualProfileEvent
    | WriteStartEvent
    | WriteDoneEvent
    | BrowseStartEvent
    | BrowseDoneEvent
    | BrowserActionEvent
    | GestureReactionEvent
    | InterruptedEvent
    | DoneEvent
    | ErrorEvent
)
