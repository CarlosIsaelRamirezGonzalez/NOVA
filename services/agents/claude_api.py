"""Lo que se le manda a la API de Claude, como modelos de Pydantic.

La librería de Anthropic recibe diccionarios. Aquí se arman modelos validados y se convierten con
`api()` justo al llamarla, en un solo lugar.

Los bloques que devuelve Claude, como su razonamiento firmado o el uso de una herramienta, se
reenvían tal cual: cambiarlos rompería la firma y la API respondería 400.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_serializer


class ApiModel(BaseModel):
    """Base de lo que se manda a la API: se convierte sin los campos vacíos y con sus alias."""

    model_config = ConfigDict(populate_by_name=True)

    def api(self) -> Any:
        """Convierte el modelo al formato que recibe la librería de Anthropic.

        Returns:
            El mismo contenido, como lo espera la librería.
        """
        return self.model_dump(exclude_none=True, by_alias=True)


class CacheControl(ApiModel):
    """Pide guardar en caché todo lo anterior a este punto, que cuesta mucho menos al releerse.

    Attributes:
        type: Tipo de caché.
    """

    type: Literal["ephemeral"] = "ephemeral"


class TextBlock(ApiModel):
    """Un bloque de texto.

    Attributes:
        type: Discriminador del bloque.
        text: El texto.
        cache_control: Si hasta aquí se guarda en caché.
    """

    type: Literal["text"] = "text"
    text: str
    cache_control: CacheControl | None = None


class Base64Source(ApiModel):
    """Una imagen en base64.

    Attributes:
        type: Cómo viene la imagen.
        media_type: Formato, como `image/jpeg`.
        data: La imagen en base64, sin el prefijo `data:`.
    """

    type: Literal["base64"] = "base64"
    media_type: str
    data: str


class ImageBlock(ApiModel):
    """Un bloque con una imagen.

    Attributes:
        type: Discriminador del bloque.
        source: La imagen.
    """

    type: Literal["image"] = "image"
    source: Base64Source


class ToolResultBlock(ApiModel):
    """Lo que pasó al ejecutar una herramienta que pidió Claude.

    Attributes:
        type: Discriminador del bloque.
        tool_use_id: Qué uso de herramienta responde.
        content: Texto, o texto e imagen.
        is_error: Si falló.
    """

    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: str | list[TextBlock | ImageBlock]
    is_error: bool = False


class ApiMessage(ApiModel):
    """Un mensaje de la conversación con Claude.

    Attributes:
        role: Quién lo dice.
        content: Texto, bloques propios, o bloques que devolvió Claude y se reenvían sin tocar.
    """

    role: Literal["user", "assistant"]
    content: str | list[Any]

    @field_serializer("content")
    def _keep_claude_blocks(self, content: str | list[Any]) -> Any:
        """Convierte los bloques propios y deja intactos los que devolvió Claude.

        Args:
            content: Contenido del mensaje.

        Returns:
            El contenido listo para la librería.
        """
        if isinstance(content, str):
            return content
        return [block.api() if isinstance(block, ApiModel) else block for block in content]


class Thinking(ApiModel):
    """Cuánto razona Claude antes de responder.

    Attributes:
        type: `disabled` para no razonar; `between_tools` para lo mínimo entre herramientas.
    """

    type: Literal["disabled", "between_tools"]


class OutputFormat(ApiModel):
    """Pide la respuesta como JSON con un esquema fijo.

    Attributes:
        type: Tipo de formato.
        json_schema: El esquema; en la API se llama `schema`.
    """

    type: Literal["json_schema"] = "json_schema"
    json_schema: JsonValue = Field(alias="schema")


class OutputConfig(ApiModel):
    """Cómo debe responder Claude.

    Attributes:
        effort: Cuánto esfuerzo pone.
        format: Formato de la respuesta, si se pide JSON.
    """

    effort: Literal["low", "medium", "high"] | None = None
    format: OutputFormat | None = None


class ToolSpec(ApiModel):
    """Una herramienta propia que Claude puede pedir.

    Attributes:
        name: Nombre de la herramienta.
        description: Cuándo usarla.
        input_schema: Esquema de sus argumentos.
        eager_input_streaming: Si sus argumentos llegan conforme se escriben.
    """

    name: str
    description: str
    input_schema: JsonValue
    eager_input_streaming: bool | None = None


class ServerTool(ApiModel):
    """Una herramienta que ejecuta Anthropic, como buscar o leer en internet.

    Attributes:
        type: Versión de la herramienta.
        name: Su nombre.
        max_uses: Cuántas veces puede usarse en una respuesta.
    """

    type: str
    name: str
    max_uses: int


class TokenTrigger(ApiModel):
    """A partir de cuántos tokens se borran resultados viejos.

    Attributes:
        type: Qué se cuenta.
        value: El límite.
    """

    type: Literal["input_tokens"] = "input_tokens"
    value: int


class KeepToolUses(ApiModel):
    """Cuántos usos de herramientas recientes se conservan al borrar los viejos.

    Attributes:
        type: Qué se conserva.
        value: Cuántos.
    """

    type: Literal["tool_uses"] = "tool_uses"
    value: int


class ClearToolUses(ApiModel):
    """Borra en el servidor de Anthropic los resultados viejos de herramientas, sin romper firmas.

    Attributes:
        type: Versión de la edición.
        trigger: Cuándo se borran.
        keep: Cuántos se conservan.
    """

    type: Literal["clear_tool_uses_20250919"] = "clear_tool_uses_20250919"
    trigger: TokenTrigger
    keep: KeepToolUses


class ContextManagement(ApiModel):
    """Ediciones de contexto que hace el servidor de Anthropic.

    Attributes:
        edits: Las ediciones.
    """

    edits: list[ClearToolUses]


def image_block(data_url: str) -> ImageBlock:
    """Convierte una foto en data URL en un bloque de imagen.

    Args:
        data_url: La foto, como `data:image/jpeg;base64,...`. Ejemplo:
            `"data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ..."`.


    Returns:
        El bloque.
    """
    header, _, data = data_url.partition(",")
    media_type = header.removeprefix("data:").removesuffix(";base64")
    return ImageBlock(source=Base64Source(media_type=media_type, data=data))
