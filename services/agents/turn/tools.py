"""Las herramientas que Claude puede pedir, y la regla de cuáles se le ofrecen en cada turno.

Las delicadas no dependen de lo que el modelo quiera: escribir en otra app y aprender mi cara solo
se ofrecen si lo pido con esas palabras en este mensaje, y nada se ofrece para reaccionar a un gesto.
"""

from pydantic import BaseModel

from services.agents.llms_service import (
    BROWSE_TOOL_NAME,
    CAMERA_TOOL_NAME,
    EMAIL_TOOL_NAME,
    FORGET_TOOL_NAME,
    LEARN_FACE_TOOL_NAME,
    MOVE_TOOL_NAME,
    SEARCH_TOOL_NAME,
    WRITE_TOOL_NAME,
)
from services.agents.turn.intents import FACE_REQUEST, WRITE_REQUEST, is_gesture
from services.schemas import (
    BrowseArguments,
    EmailArguments,
    EmptyArguments,
    MoveArguments,
    SearchArguments,
    ToolDefinition,
    WriteArguments,
)

# Con una herramienta, el modelo decide buscar mucho más seguido que con una etiqueta de texto.
WEB_SEARCH_TOOL = ToolDefinition(
    name=SEARCH_TOOL_NAME,
    description=(
        "Search the internet. Call this whenever Carlos asks you to search, or when the answer "
        "depends on current facts: news, weather, prices, exchange rates, scores, champions, or "
        "recent events. Never answer those from memory. Not needed for conversation, opinions, "
        "or general knowledge that doesn't change."
    ),
    parameters=SearchArguments.model_json_schema(),
)
# Con una etiqueta, Claude a veces contestaba que no podía olvidar en lugar de borrar.
FORGET_TOOL = ToolDefinition(
    name=FORGET_TOOL_NAME,
    description=(
        "Really erase something from your memory. Call this whenever Carlos asks you to forget or "
        "erase something, including vague requests like \"olvida eso\". You can always do it. The "
        "app works out what to erase from his message, and then you confirm."
    ),
    parameters=EmptyArguments.model_json_schema(),
)
# Con una etiqueta, Claude a veces contestaba sin mirar, aunque se lo pidiera varias veces.
# Carlos quiere que también mire por su cuenta cuando la plática lo pide, no solo si dice "mira".
CAMERA_TOOL = ToolDefinition(
    name=CAMERA_TOOL_NAME,
    description=(
        "Take one photo with Carlos's camera and see it; if it is off, it turns on just for this. Call "
        "this whenever he asks what you see (\"¿qué ves?\", \"¿cómo vengo hoy?\"), or asks you to look or to "
        "see, or asks about something or someone he is showing you. He also wants you to look on your "
        "own judgment when seeing him would clearly help you answer: he says he doesn't feel good about "
        "how he looks, he sounds unwell or upset, he mentions someone who is with him right now, or he "
        "talks about something in front of him. Never answer about what he is showing without calling "
        "it first. Not needed for ordinary conversation, news, or questions."
    ),
    parameters=EmptyArguments.model_json_schema(),
)
WRITE_TOOL = ToolDefinition(
    name=WRITE_TOOL_NAME,
    description=(
        "Type text in the app Carlos has open, at his cursor. Call this only when he explicitly asks "
        "you, in his last message, to write, reply, or finish something there, such as a WhatsApp "
        "message. You will see only that window while drafting. It types but can never press send: "
        "he reviews and sends it himself. Put what he wants said in instructions, with his details. "
        "Don't write the reply yourself when you call it."
    ),
    parameters=WriteArguments.model_json_schema(),
)
MOVE_TOOL = ToolDefinition(
    name=MOVE_TOOL_NAME,
    description=(
        "Move yourself on Carlos's screen: you float over his desktop like a pet. Call this whenever "
        "he asks you to move or says you're in the way, such as \"quítate\", \"muévete\", \"hazte a "
        "un lado\", or \"no me dejas ver\". You haven't moved unless you call it. Use away when you're blocking his view or he "
        "just says to move; a direction or corner if he names one; stay to stop wandering; roam to "
        "wander freely again; hide to disappear until he calls you; spin to do a full turn when he asks "
        "you to turn around or spin (\"da una vuelta\"); show_back to show him your back for a moment "
        "(\"voltéate\", \"enséñame la espalda\"); dance when he asks you to dance (\"baila\")."
    ),
    parameters=MoveArguments.model_json_schema(),
)
EMAIL_TOOL = ToolDefinition(
    name=EMAIL_TOOL_NAME,
    description=(
        "Email Carlos a written report: research, notes, a summary of what you talked about, a plan, "
        "diagrams, or anything he wants to read later. Call this whenever he asks you to send, email "
        "or mail him something (\"mándame un correo con...\", \"envíame un reporte de...\"). It only "
        "ever goes to his own inbox. It runs in the background and takes a few minutes; a stronger "
        "model researches the web if needed and draws diagrams. Put in request everything he wants "
        "in it, with his details. Don't write the report yourself when you call it."
    ),
    parameters=EmailArguments.model_json_schema(),
)
# Solo se ofrece cuando le hablo desde la extensión de Chrome, que es la que tiene el navegador.
BROWSE_TOOL = ToolDefinition(
    name=BROWSE_TOOL_NAME,
    description=(
        "Use Carlos's Chrome browser for him: open pages, read what he has open, search a site, "
        "compare, fill in a form, reply to a message, add things to his cart, or prepare steps for a "
        "problem he mentions. Call this whenever "
        "he asks you to do something in his browser or on a website, or refers to anything on the "
        "page he has open, even without saying \"browser\" (\"búscame vuelos en...\", \"abre mi correo y...\", "
        "\"¿qué dice esta página?\", \"llena esto con...\"). A stronger model does it step by step and "
        "finishes it, including sending messages and submitting forms; only payments wait for his "
        "OK. Put in task everything he wants, with his details and the exact words to send if you "
        "wrote them. Don't do the task yourself when you call it."
    ),
    parameters=BrowseArguments.model_json_schema(),
)
LEARN_FACE_TOOL = ToolDefinition(
    name=LEARN_FACE_TOOL_NAME,
    description=(
        "Learn Carlos's face, so you can recognize him in the photos he asks for. Call this only when "
        "he asks you to learn or remember his own face. It takes three quick photos, and his face is "
        "stored only on this computer. It can't learn anyone else's face."
    ),
    parameters=EmptyArguments.model_json_schema(),
)


class AvailableTools(BaseModel):
    """Qué herramientas existen en esta Nova; en la web, por ejemplo, no hay escritorio ni caras.

    Attributes:
        web_search: Si puede buscar en internet.
        reports: Si hay cuenta de Gmail para mandar reportes.
        writer: Si puede escribir en la app al frente.
        faces: Si puede reconocer caras.
        browser: Si hay un navegador conectado en este turno.
    """

    web_search: bool = False
    reports: bool = False
    writer: bool = False
    faces: bool = False
    browser: bool = False


class ToolPermissions(BaseModel):
    """Qué herramientas delicadas acepta la primera respuesta del turno; las demás siempre valen.

    Attributes:
        write: Escribir en la app al frente.
        learn_face: Aprender mi cara.
        browse: Usar mi navegador.
        email: Mandar un reporte por correo.
    """

    write: bool = False
    learn_face: bool = False
    browse: bool = False
    email: bool = False


def choose_tools(text: str, available: AvailableTools) -> tuple[list[ToolDefinition], ToolPermissions]:
    """Elige las herramientas que tienen sentido en este turno.

    Olvidar y moverse se ofrecen siempre. Mirar y mandar un correo, salvo al reaccionar a un gesto.
    Escribir y aprender mi cara, solo si lo pido en este mensaje.

    Args:
        text: Mi mensaje, o la descripción de un gesto entre corchetes. Ejemplo:
            `"Nova, escríbele a Mia que ya voy en camino"`.

        available: Qué herramientas existen ahora.

    Returns:
        Las herramientas que se ofrecen a Claude, y cuáles delicadas se aceptan.
    """
    gesture = is_gesture(text)
    tools = [FORGET_TOOL, MOVE_TOOL]
    # Claude decide cuándo mirar, también sin que se lo pidan; los gestos ya traen su foto.
    if not gesture:
        tools.append(CAMERA_TOOL)
    if available.web_search:
        tools.append(WEB_SEARCH_TOOL)
    if available.reports and not gesture:
        tools.append(EMAIL_TOOL)
    permissions = ToolPermissions(
        write=available.writer and not gesture and bool(WRITE_REQUEST.search(text)),
        learn_face=available.faces and bool(FACE_REQUEST.search(text)),
        browse=available.browser and not gesture,
        email=available.reports,
    )
    if permissions.write:
        tools.append(WRITE_TOOL)
    if permissions.learn_face:
        tools.append(LEARN_FACE_TOOL)
    if permissions.browse:
        tools.append(BROWSE_TOOL)
    return tools, permissions
