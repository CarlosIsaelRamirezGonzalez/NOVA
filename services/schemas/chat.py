"""Lo que Nova le pide a Claude: mensajes, herramientas, argumentos y lo que responde."""
from typing import Literal

from pydantic import BaseModel, Field, JsonValue

from services.schemas.common import MessageRole, MovePlace, UsagePurpose


class TextPart(BaseModel):
    """Parte de texto de un mensaje con varias partes.

    Attributes:
        type: Discriminador de la parte.
        text: Contenido de texto.
    """

    type: Literal["text"] = "text"
    text: str


class ImageUrl(BaseModel):
    """Referencia a una imagen dentro de un mensaje.

    Attributes:
        url: Imagen como data URL.
        detail: Nivel de detalle; a menor detalle, menor costo.
    """

    url: str
    detail: Literal["low", "high"] = "low"


class ImagePart(BaseModel):
    """Parte de imagen de un mensaje con varias partes.

    Attributes:
        type: Discriminador de la parte.
        image_url: Imagen adjunta.
    """

    type: Literal["image_url"] = "image_url"
    image_url: ImageUrl


class ChatMessage(BaseModel):
    """Un mensaje enviado a la API de chat.

    Attributes:
        role: Quién escribió el mensaje.
        content: Texto del mensaje, o varias partes si incluye una imagen.
    """

    role: MessageRole
    content: str | list[TextPart | ImagePart]


class ToolDefinition(BaseModel):
    """Función que el modelo puede pedir que se ejecute.

    Attributes:
        name: Nombre de la función.
        description: Cuándo debe usarla el modelo.
        parameters: Esquema JSON de sus argumentos, generado desde un modelo Pydantic.
    """

    name: str
    description: str
    parameters: JsonValue


class EmptyArguments(BaseModel):
    """Argumentos de una herramienta que no necesita ninguno."""


class SearchArguments(BaseModel):
    """Argumentos con los que el modelo pide una búsqueda en internet.

    Attributes:
        query: Qué buscar, corto y específico.
    """

    query: str


class MoveArguments(BaseModel):
    """Argumentos con los que el modelo pide moverse por la pantalla.

    Attributes:
        place: A dónde ir, o `stay`, `roam`, `hide`, `spin`, `show_back` y `dance` para quedarse,
            pasear, ocultarse, dar una vuelta completa, enseñar la espalda o bailar.
    """

    place: MovePlace


class EmailArguments(BaseModel):
    """Argumentos con los que el modelo pide mandarme un reporte por correo.

    Attributes:
        request: Qué quiero en el correo, con todos los detalles que di: el tema, si hay que
            investigar, si lleva diagramas, y qué de la conversación hay que incluir.
    """

    request: str


class WriteArguments(BaseModel):
    """Argumentos con los que el modelo pide escribir en la app al frente.

    Attributes:
        instructions: Qué quiero que se escriba, con los datos que di.
    """

    instructions: str


class BrowseArguments(BaseModel):
    """Argumentos con los que el modelo pide usar mi navegador.

    Attributes:
        task: Qué quiero que haga, con los datos que di.
    """

    task: str


class ChatRequest(BaseModel):
    """Petición al modelo de lenguaje.

    Attributes:
        purpose: Para qué es la llamada; separa el gasto en la vista de gastos.
        model: Identificador del modelo.
        messages: Historial completo; el primer mensaje es el prompt de sistema.
        output_schema: Esquema JSON de la respuesta, si debe ser estructurada.
        tools: Herramientas que el modelo puede pedir, si tiene alguna en esta llamada.
    """

    purpose: UsagePurpose = "conversation"
    model: str
    messages: list[ChatMessage]
    output_schema: JsonValue | None = None
    tools: list[ToolDefinition] | None = None


class WebSearchResult(BaseModel):
    """Lo que encontró una búsqueda en internet.

    Attributes:
        text: Resumen de lo encontrado.
        sources: Enlaces de donde salió la información.
    """

    text: str
    sources: list[str] = Field(default_factory=list)


class StreamedReply(BaseModel):
    """Resultado de una llamada completa al modelo.

    Attributes:
        raw_text: Respuesta tal como llegó, con sus etiquetas.
        photo_requested: Si Nova pidió ver la cámara.
        forget_requested: Si Nova decidió olvidar algo.
        search_query: Lo que Nova quiere buscar en internet, si pidió hacerlo.
        write_instructions: Lo que Nova debe escribir en la app al frente, si pidió hacerlo.
        move_place: A dónde quiere moverse Nova en la pantalla, si pidió hacerlo.
        learn_face_requested: Si Nova debe aprender mi cara porque se lo pedí.
        email_request: Lo que debe llevar el reporte por correo, si pidió mandarlo.
        browse_task: Lo que Nova debe hacer en mi navegador, si pidió usarlo.
    """

    raw_text: str = ""
    photo_requested: bool = False
    forget_requested: bool = False
    search_query: str | None = None
    write_instructions: str | None = None
    move_place: MovePlace | None = None
    learn_face_requested: bool = False
    email_request: str | None = None
    browse_task: str | None = None


class ClaudeUsage(BaseModel):
    """Tokens que reportó Claude en una llamada.

    Attributes:
        input_tokens: Entrada sin caché.
        cache_write_tokens: Entrada guardada en caché.
        cache_read_tokens: Entrada leída de la caché.
        output_tokens: Salida.
        searches: Búsquedas web que hizo la API.
    """

    input_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0
    searches: int = 0
