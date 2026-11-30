"""La versión web: qué piezas se encienden, la sesión y la contraseña."""
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints


class ServerFeatures(BaseModel):
    """Piezas que se encienden según dónde corre Nova.

    En la Mac todo está disponible. En Vercel no hay micrófono, ni escritorio, ni espacio para
    los modelos locales, y cada instancia vive poco.

    Attributes:
        microphone: Escucha con Vosk y Whisper desde el servidor.
        desktop: Escribe en la app al frente y mueve la ventana.
        faces: Reconoce la cara con InsightFace.
        semantic_search: Busca recuerdos por significado con fastembed y Qdrant.
        vault: Genera la bóveda de Obsidian.
        serverless: Corre en instancias que viven poco: baja la memoria al conectarse y la sube
            al terminar cada turno, en lugar de cada 30 segundos.
    """

    microphone: bool = True
    desktop: bool = True
    faces: bool = True
    semantic_search: bool = True
    vault: bool = True
    serverless: bool = False


class SessionStatus(BaseModel):
    """Si la interfaz necesita pedir la contraseña antes de conectarse.

    Attributes:
        required: Si este servidor pide contraseña; en la Mac no.
        authenticated: Si el navegador ya tiene una sesión válida.
        token: Sesión firmada para la extensión, que no puede usar la cookie; solo si la pidió.
    """

    required: bool
    authenticated: bool
    token: str | None = None


class LoginRequest(BaseModel):
    """Contraseña que envía la pantalla de acceso de la versión web.

    Attributes:
        password: Lo que escribió el usuario; nunca se guarda ni se registra.
        want_token: Si la sesión debe volver también como token, para la extensión.
    """

    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]
    want_token: bool = False


class SocketAuth(BaseModel):
    """Primer mensaje de la extensión por el WebSocket: su sesión, que no viaja en una cookie.

    Attributes:
        type: Discriminador del mensaje.
        token: Sesión firmada que recibió al entrar.
    """

    type: Literal["auth"] = "auth"
    token: Annotated[str, StringConstraints(max_length=200)]
