"""El navegador: las acciones que pide Claude, lo que responde la extensión y cómo terminó."""
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from services.schemas.common import (
    MAX_BROWSER_TEXT_CHARS,
    MAX_PHOTO_DATA_URL_CHARS,
    BrowserActionName,
    BrowseStatus,
)


class NavigateArguments(BaseModel):
    """Argumentos para abrir una dirección.

    Attributes:
        url: Dirección completa, con `https://`.
    """

    url: str


class SwitchTabArguments(BaseModel):
    """Argumentos para cambiar de pestaña.

    Attributes:
        tab_id: Número de la pestaña, como lo da `list_tabs`.
    """

    tab_id: int


class ClickArguments(BaseModel):
    """Argumentos para dar clic.

    Attributes:
        ref: Número del elemento, como lo da `read_page`.
    """

    ref: int


class TypeArguments(BaseModel):
    """Argumentos para escribir en un campo.

    Attributes:
        ref: Número del campo, como lo da `read_page`.
        text: Lo que se escribe; reemplaza lo que tuviera.
        submit: Si después se envía el formulario, como al presionar Enter.
    """

    ref: int
    text: str
    submit: bool = False


class ScrollArguments(BaseModel):
    """Argumentos para desplazar la página.

    Attributes:
        direction: Hacia dónde.
    """

    direction: Literal["up", "down"]


class LeaveNoteArguments(BaseModel):
    """Argumentos para dejarme una nota en la página.

    Attributes:
        text: Lo que dice la nota: un paso corto, en español.
        ref: Elemento junto al que va la nota, como lo da `read_page`; sin él, va en una esquina.
    """

    text: Annotated[str, StringConstraints(max_length=300)]
    ref: int | None = None


class GroupTabsArguments(BaseModel):
    """Argumentos para agrupar pestañas.

    Attributes:
        title: Nombre del grupo, corto.
        tab_ids: Pestañas que van en el grupo, como las dan `read_page` y `list_tabs`.
    """

    title: Annotated[str, StringConstraints(max_length=40)]
    tab_ids: list[int]


class BrowserAction(BaseModel):
    """Una acción que la extensión ejecuta en el navegador.

    Attributes:
        name: Qué hacer.
        url: Dirección, al navegar o abrir una pestaña.
        tab_id: Pestaña, al cambiar de pestaña.
        ref: Elemento de la página, al dar clic o escribir.
        text: Texto, al escribir.
        submit: Si se envía el formulario después de escribir.
        direction: Hacia dónde desplazar la página.
        title: Nombre del grupo de pestañas.
        tab_ids: Pestañas que se agrupan.
    """

    name: BrowserActionName
    url: str | None = None
    tab_id: int | None = None
    ref: int | None = None
    text: Annotated[str, StringConstraints(max_length=2000)] | None = None
    submit: bool = False
    direction: Literal["up", "down"] | None = None
    title: Annotated[str, StringConstraints(max_length=40)] | None = None
    tab_ids: list[int] | None = None


class BrowserActionEvent(BaseModel):
    """Pide a la extensión una acción en el navegador.

    Attributes:
        type: Discriminador del evento.
        request_id: Identificador para reconocer la respuesta.
        action: Qué hacer.
    """

    type: Literal["browser_action"] = "browser_action"
    request_id: str
    action: BrowserAction


class BrowserResultRequest(BaseModel):
    """Lo que pasó al ejecutar una acción en el navegador.

    Attributes:
        type: Discriminador de la petición.
        request_id: Identificador de la acción que se responde.
        ok: Si se pudo hacer.
        text: Lo que se ve en la página, o por qué no se pudo.
        screenshot: Captura de la pestaña en JPEG, si se pidió.
    """

    type: Literal["browser_result"] = "browser_result"
    request_id: str
    ok: bool
    text: Annotated[str, StringConstraints(max_length=MAX_BROWSER_TEXT_CHARS)] = ""
    screenshot: (
        Annotated[
            str,
            StringConstraints(
                pattern=r"^data:image/jpeg;base64,[A-Za-z0-9+/=]+$",
                max_length=MAX_PHOTO_DATA_URL_CHARS,
            ),
        ]
        | None
    ) = None


class BrowseResult(BaseModel):
    """Cómo terminó una tarea en el navegador.

    Attributes:
        status: Si la terminó, si se quedó a medias o si falló.
        summary: Lo que hizo y encontró, en pocas frases.
    """

    status: BrowseStatus
    summary: str


class BrowseStartEvent(BaseModel):
    """Aviso de que Nova empezó a usar el navegador.

    Attributes:
        type: Discriminador del evento.
        task: Qué va a hacer.
    """

    type: Literal["browse_start"] = "browse_start"
    task: str


class BrowseDoneEvent(BaseModel):
    """Aviso de que Nova terminó de usar el navegador.

    Attributes:
        type: Discriminador del evento.
    """

    type: Literal["browse_done"] = "browse_done"


# Un número aleatorio de 16 bytes en hexadecimal, o una firma HMAC-SHA256 en hexadecimal.
BridgeHex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32,64}$")]


class BridgeHello(BaseModel):
    """Saludo del puente entre la extensión y la Mac: cada lado prueba que conoce el código.

    La extensión lo manda con un número al azar. La Mac contesta con el suyo y la firma del de la
    extensión; así la extensión sabe que no le habla otro programa que tomó el puerto.

    Attributes:
        type: Discriminador del mensaje.
        nonce: Número al azar que el otro lado debe firmar.
        proof: Firma del número del otro lado con el código; la extensión no la manda.
    """

    type: Literal["hello"] = "hello"
    nonce: BridgeHex
    proof: BridgeHex | None = None


class BridgeProof(BaseModel):
    """Respuesta de la extensión: la firma del número de la Mac con el código de emparejamiento.

    Attributes:
        type: Discriminador del mensaje.
        proof: Firma HMAC-SHA256 en hexadecimal.
    """

    type: Literal["proof"] = "proof"
    proof: BridgeHex
