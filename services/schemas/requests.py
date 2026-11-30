"""Lo que la pantalla le manda al servidor por el WebSocket."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

from services.schemas.browser import BrowserResultRequest
from services.schemas.common import MAX_MESSAGE_CHARS, MAX_PHOTO_DATA_URL_CHARS, Gesture


class ListenRequest(BaseModel):
    """Petición del navegador para encender o apagar el micrófono.

    Attributes:
        type: Discriminador de la petición.
        enabled: Si el micrófono debe quedar escuchando.
    """

    type: Literal["listen"] = "listen"
    enabled: bool


class MicGateRequest(BaseModel):
    """Aviso del navegador de si se puede escuchar: mientras Nova habla, no.

    Attributes:
        type: Discriminador de la petición.
        open: Si se puede escuchar ahora.
        camera_on: Si la cámara está encendida, para el turno que se inicie por voz.
    """

    type: Literal["mic_gate"] = "mic_gate"
    open: bool
    camera_on: bool = False


class UsageRequest(BaseModel):
    """Petición del navegador para ver los gastos de las APIs.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["usage"] = "usage"


class BrainRequest(BaseModel):
    """Petición del navegador para ver el cerebro de Nova.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["brain"] = "brain"


class VisualProfileRequest(BaseModel):
    """Petición del navegador para ver la memoria visual.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["visual_profile"] = "visual_profile"


class ForgetVisualRequest(BaseModel):
    """Petición del navegador para borrar observaciones visuales.

    Attributes:
        type: Discriminador de la petición.
        observation_id: Observación que se va a borrar; sin ella, se borran todas.
    """

    type: Literal["forget_visual"] = "forget_visual"
    observation_id: int | None = None


class ForgetFaceRequest(BaseModel):
    """Petición del navegador para borrar la huella de la cara.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["forget_face"] = "forget_face"


class ForgetMemoryRequest(BaseModel):
    """Petición del navegador para borrar un recuerdo concreto.

    Attributes:
        type: Discriminador de la petición.
        memory_id: Recuerdo que se va a borrar.
    """

    type: Literal["forget_memory"] = "forget_memory"
    memory_id: int


class PhotoResponse(BaseModel):
    """Respuesta del navegador a una petición de foto.

    Attributes:
        type: Discriminador de la petición.
        request_id: Identificador de la petición que se responde.
        data_url: Foto en JPEG, o `None` si la cámara está apagada.
    """

    type: Literal["photo"] = "photo"
    request_id: str
    data_url: (
        Annotated[
            str,
            StringConstraints(
                pattern=r"^data:image/jpeg;base64,[A-Za-z0-9+/=]+$",
                max_length=MAX_PHOTO_DATA_URL_CHARS,
            ),
        ]
        | None
    ) = None


class GestureRequest(BaseModel):
    """Aviso del navegador de que detectó un gesto de la mano en la cámara.

    Attributes:
        type: Discriminador de la petición.
        name: Gesto detectado.
    """

    type: Literal["gesture"] = "gesture"
    name: Gesture


class InterruptRequest(BaseModel):
    """Petición del navegador para interrumpir a Nova mientras responde o habla.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["interrupt"] = "interrupt"


class CalmRequest(BaseModel):
    """Petición del navegador para calmar a Nova.

    Attributes:
        type: Discriminador de la petición.
    """

    type: Literal["calm"] = "calm"


class ChatRequestMessage(BaseModel):
    """Mensaje que el usuario le envía a Nova desde el navegador.

    Attributes:
        type: Discriminador de la petición.
        text: Lo que escribió o dictó el usuario, ya sin espacios sobrantes.
        camera_on: Si la cámara está encendida en este momento.
        browser_on: Si llega desde la extensión de Chrome, que puede usar el navegador.
    """

    type: Literal["chat"] = "chat"
    camera_on: bool = False
    browser_on: bool = False
    text: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS),
    ]


# Valida lo que llega del navegador y elige el modelo según el campo `type`.
CLIENT_REQUEST = TypeAdapter(
    Annotated[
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
        | BrowserResultRequest,
        Field(discriminator="type"),
    ]
)
