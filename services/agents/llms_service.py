"""Cliente de Claude: convierte las peticiones de Nova al formato de la API de Anthropic."""

from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic
from pydantic import ValidationError

from services.agents.claude_api import (
    ApiMessage,
    ApiModel,
    CacheControl,
    ImageBlock,
    OutputConfig,
    OutputFormat,
    TextBlock,
    Thinking,
    ToolSpec,
    image_block,
)
from services.chunk.name_filter import strip_name
from services.context.usage_service import UsageService
from services.schemas import (
    BrowseArguments,
    ChatMessage,
    ChatRequest,
    ClaudeUsage,
    ImagePart,
    EmailArguments,
    MoveArguments,
    SearchArguments,
    TextPart,
    WriteArguments,
)

MAX_OUTPUT_TOKENS = 16000
MAX_QUERY_CHARS = 200
MAX_WRITE_INSTRUCTION_CHARS = 400
MAX_EMAIL_REQUEST_CHARS = 1200
MAX_BROWSE_TASK_CHARS = 800
SEARCH_TOOL_NAME = "web_search"
FORGET_TOOL_NAME = "forget_memory"
CAMERA_TOOL_NAME = "look_through_camera"
WRITE_TOOL_NAME = "write_in_front_app"
MOVE_TOOL_NAME = "move_on_screen"
LEARN_FACE_TOOL_NAME = "learn_my_face"
EMAIL_TOOL_NAME = "email_report"
BROWSE_TOOL_NAME = "use_browser"
# En una conversación en vivo importa empezar a hablar pronto: razonar costaba varios segundos.
NO_THINKING = Thinking(type="disabled")
EFFORT = "low"
# Si Claude no responde, Nova lo dice en vez de quedarse callada.
REFUSAL_REPLY = "No puedo seguir con eso, pero dime en qué más te ayudo."
CONTINUATION_NOTE = "(La conversación continúa desde antes.)"


def _note(text: str) -> str:
    """Marca un texto como nota de la aplicación, para distinguirlo de lo que digo yo.

    Args:
        text: Contenido de la nota. Ejemplo: `"Pasaron 3 horas desde la última plática."`.

    Returns:
        El texto entre etiquetas. Ejemplo:
        `"<system_note>\\nPasaron 3 horas desde la última plática.\\n</system_note>"`.
    """
    safe_text = text.replace("</system_note>", "")
    return f"<system_note>\n{safe_text}\n</system_note>"


def _content_block(part: TextPart | ImagePart) -> TextBlock | ImageBlock:
    """Convierte una parte de un mensaje al formato de la API.

    Args:
        part: Texto o imagen.

    Returns:
        El bloque de contenido.
    """
    if isinstance(part, TextPart):
        return TextBlock(text=part.text)
    # Las fotos llegan como data URL: `data:image/jpeg;base64,...`.
    return image_block(part.image_url.url)


def _api_messages(messages: list[ChatMessage]) -> list[ApiMessage]:
    """Convierte el historial al formato de la API.

    Las notas de sistema pueden ir en cualquier parte del historial de Nova, pero la API solo las
    admite en ciertas posiciones. Por eso se envían como mensajes de usuario marcados.

    Args:
        messages: Mensajes de la conversación, sin el prompt de sistema.

    Returns:
        Los mensajes para la API.
    """
    converted: list[ApiMessage] = []
    for message in messages:
        if isinstance(message.content, list):
            content: str | list[TextBlock | ImageBlock] = [_content_block(part) for part in message.content]
        elif message.role == "system":
            content = _note(message.content)
        elif message.content.strip():
            # Las respuestas viejas traen mi nombre a cada rato; si se le muestran así, lo imita.
            text = strip_name(message.content) if message.role == "assistant" else message.content
            content = text.rstrip()
        else:
            continue
        role = "assistant" if message.role == "assistant" else "user"

        # La conversación debe empezar con un mensaje de usuario, aunque el recorte deje otra cosa.
        if not converted and role == "assistant":
            converted.append(ApiMessage(role="user", content=CONTINUATION_NOTE))
        converted.append(ApiMessage(role=role, content=content))
    return converted


class ChatParams(ApiModel):
    """Una llamada de conversación a Claude.

    Attributes:
        model: Modelo que responde.
        max_tokens: Límite de la respuesta.
        thinking: Sin razonar antes de responder.
        output_config: Esfuerzo y, si se pide, el esquema JSON de la respuesta.
        system: El prompt de sistema, en caché.
        messages: La conversación.
        tools: Herramientas que puede pedir, si las hay.
    """

    model: str
    max_tokens: int = MAX_OUTPUT_TOKENS
    thinking: Thinking = NO_THINKING
    output_config: OutputConfig
    system: list[TextBlock]
    messages: list[ApiMessage]
    tools: list[ToolSpec] | None = None


def _api_params(request: ChatRequest) -> ChatParams:
    """Construye los parámetros de una llamada a la API.

    Args:
        request: Petición de Nova; su primer mensaje es el prompt de sistema.

    Returns:
        Los parámetros; se convierten al formato de la librería con `api()`.
    """
    system_prompt, *messages = request.messages
    output_format = None if request.output_schema is None else OutputFormat(json_schema=request.output_schema)
    tools = [
        ToolSpec(name=tool.name, description=tool.description, input_schema=tool.parameters, eager_input_streaming=True)
        for tool in request.tools or []
    ]
    return ChatParams(
        model=request.model,
        output_config=OutputConfig(effort=EFFORT, format=output_format),
        # El prompt no cambia entre turnos: en caché cuesta mucho menos.
        system=[TextBlock(text=system_prompt.content, cache_control=CacheControl())],
        messages=_api_messages(messages),
        tools=tools or None,
    )


def claude_usage(usage: object) -> ClaudeUsage:
    """Convierte los tokens que reporta la API.

    Args:
        usage: Objeto `usage` de una respuesta de Claude.

    Returns:
        Los tokens, con cero en lo que la API no haya reportado.
    """
    tools = getattr(usage, "server_tool_use", None)
    return ClaudeUsage(
        input_tokens=usage.input_tokens or 0,
        cache_write_tokens=usage.cache_creation_input_tokens or 0,
        cache_read_tokens=usage.cache_read_input_tokens or 0,
        output_tokens=usage.output_tokens or 0,
        searches=getattr(tools, "web_search_requests", 0) or 0,
    )


class LLMService:
    """Pide respuestas a Claude y las entrega token por token."""

    def __init__(self, client: AsyncAnthropic, usage: UsageService | None = None) -> None:
        """Guarda el cliente.

        Args:
            client: Cliente de la API de Anthropic.
            usage: Registro de gastos; sin él, no se lleva la cuenta.
        """
        self.client = client
        self.usage = usage

    async def stream_response(self, request: ChatRequest) -> AsyncIterator[str]:
        """Entrega la respuesta de Claude mientras se genera.

        Una herramienta pedida por el modelo se entrega al final como su etiqueta, por ejemplo
        `[[search: ...]]`, para que siga el mismo camino que las demás etiquetas.

        Args:
            request: Petición con el historial de la conversación.

        Yields:
            Cada fragmento de texto no vacío, en orden.
        """
        tool_name = ""
        tool_arguments = ""
        # Solo se usa una herramienta por turno: si pide dos, sus argumentos no deben mezclarse.
        tool_index: int | None = None
        async with self.client.messages.stream(**_api_params(request).api()) as stream:
            # Se registra aunque yo la interrumpa: lo ya generado también se cobra.
            try:
                async for event in stream:
                    is_start = event.type == "content_block_start"
                    is_tool_start = is_start and event.content_block.type == "tool_use"
                    if is_tool_start and tool_index is None:
                        tool_name, tool_index = event.content_block.name, event.index
                    if event.type != "content_block_delta":
                        continue
                    if event.delta.type == "text_delta" and event.delta.text:
                        yield event.delta.text
                    elif event.delta.type == "input_json_delta" and event.index == tool_index:
                        tool_arguments += event.delta.partial_json
                final = await stream.get_final_message()
            finally:
                if self.usage and stream.current_message_snapshot:
                    usage = claude_usage(stream.current_message_snapshot.usage)
                    self.usage.record_claude(request.purpose, usage)

        if final.stop_reason == "refusal":
            print(f"[LLM] refusal: {final.stop_details}", flush=True)
            yield REFUSAL_REPLY
        elif tool_name == FORGET_TOOL_NAME:
            yield "[[forget]]"
        elif tool_name == CAMERA_TOOL_NAME:
            yield "[[photo]]"
        elif tool_name == SEARCH_TOOL_NAME:
            yield self._search_tag(tool_arguments)
        elif tool_name == LEARN_FACE_TOOL_NAME:
            yield "[[learn_face]]"
        elif tool_name == MOVE_TOOL_NAME:
            yield self._move_tag(tool_arguments)
        elif tool_name == WRITE_TOOL_NAME:
            yield self._write_tag(tool_arguments)
        elif tool_name == EMAIL_TOOL_NAME:
            yield self._email_tag(tool_arguments)
        elif tool_name == BROWSE_TOOL_NAME:
            yield self._browse_tag(tool_arguments)

    async def complete(self, request: ChatRequest) -> str:
        """Pide una respuesta completa, sin stream.

        Args:
            request: Petición para la API.

        Returns:
            El texto de la respuesta. Ejemplo: `"Platicaron sobre el viaje a Cancún."`.

        Raises:
            RuntimeError: Si Claude no devolvió texto.
        """
        response = await self.client.messages.create(**_api_params(request).api())
        if self.usage:
            self.usage.record_claude(request.purpose, claude_usage(response.usage))
        text = "".join(block.text for block in response.content if block.type == "text")
        if not text:
            raise RuntimeError(f"Claude returned no text: {response.stop_reason}")
        return text

    @staticmethod
    def _search_tag(arguments: str) -> str:
        """Convierte los argumentos de la herramienta en una etiqueta de búsqueda.

        Args:
            arguments: Argumentos en JSON. Ejemplo: `'{"query": "clima en Monterrey"}'`.

        Returns:
            La etiqueta, o una cadena vacía si los argumentos no son válidos. Ejemplo:
            `"[[search: clima en Monterrey]]"`.
        """
        try:
            query = SearchArguments.model_validate_json(arguments).query
        except ValidationError:
            return ""

        # Los corchetes romperían la etiqueta, y Nova acabaría leyéndola en voz alta.
        clean_query = query.replace("[", " ").replace("]", " ").strip()[:MAX_QUERY_CHARS]
        return f"[[search: {clean_query}]]" if clean_query else ""

    @staticmethod
    def _move_tag(arguments: str) -> str:
        """Convierte los argumentos de la herramienta en una etiqueta de movimiento.

        Args:
            arguments: Argumentos en JSON. Ejemplo: `'{"place": "top_left"}'`.

        Returns:
            La etiqueta, o una cadena vacía si los argumentos no son válidos. Ejemplo:
            `"[[move: top_left]]"`.
        """
        try:
            return f"[[move: {MoveArguments.model_validate_json(arguments).place}]]"
        except ValidationError:
            return ""

    @staticmethod
    def _write_tag(arguments: str) -> str:
        """Convierte los argumentos de la herramienta en una etiqueta de escritura.

        Args:
            arguments: Argumentos en JSON. Ejemplo:
                `'{"instructions": "Un correo para pedir vacaciones"}'`.

        Returns:
            La etiqueta, o una cadena vacía si los argumentos no son válidos. Ejemplo:
            `"[[write: Un correo para pedir vacaciones]]"`.
        """
        try:
            instructions = WriteArguments.model_validate_json(arguments).instructions
        except ValidationError:
            return ""

        clean = instructions.replace("[", " ").replace("]", " ").strip()
        clean = clean[:MAX_WRITE_INSTRUCTION_CHARS].strip()
        return f"[[write: {clean}]]" if clean else ""

    @staticmethod
    def _email_tag(arguments: str) -> str:
        """Convierte los argumentos de la herramienta en una etiqueta de correo.

        Args:
            arguments: Argumentos en JSON. Ejemplo:
                `'{"request": "Resumen de lo que platicamos hoy"}'`.

        Returns:
            La etiqueta, o una cadena vacía si los argumentos no son válidos. Ejemplo:
            `"[[email: Resumen de lo que platicamos hoy]]"`.
        """
        try:
            request = EmailArguments.model_validate_json(arguments).request
        except ValidationError:
            return ""

        clean = request.replace("[", " ").replace("]", " ").strip()
        clean = clean[:MAX_EMAIL_REQUEST_CHARS].strip()
        return f"[[email: {clean}]]" if clean else ""

    @staticmethod
    def _browse_tag(arguments: str) -> str:
        """Convierte los argumentos de la herramienta en una etiqueta de navegador.

        Args:
            arguments: Argumentos en JSON. Ejemplo: `'{"task": "Busca vuelos a Cancún"}'`.

        Returns:
            La etiqueta, o una cadena vacía si los argumentos no son válidos. Ejemplo:
            `"[[browse: Busca vuelos a Cancún]]"`.
        """
        try:
            task = BrowseArguments.model_validate_json(arguments).task
        except ValidationError:
            return ""

        clean = task.replace("[", " ").replace("]", " ").strip()
        clean = clean[:MAX_BROWSE_TASK_CHARS].strip()
        return f"[[browse: {clean}]]" if clean else ""
