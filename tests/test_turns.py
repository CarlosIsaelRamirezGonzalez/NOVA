"""Lo que decide un turno: qué herramientas se ofrecen y lo que el código decide sin preguntarle a Claude.

Hablan con el servidor como la interfaz, con Claude, ElevenLabs y cada herramienta simulados: ninguna
prueba busca en internet, manda correos ni teclea en la Mac.
"""



from services.schemas import (
    ChatRequest,
    ChatRequestMessage,
    GestureRequest,
    PhotoResponse,
)
from tests.helpers import (
    Screen,
)

PHOTO = "data:image/jpeg;base64,AAAA"
QUIET_SECONDS = 0.2
SEARCH_PHRASES = {"Déjame buscarlo.", "A ver, lo busco.", "Dame un momento, lo checo.", "Ahorita lo busco."}
EMAIL_PHRASES = {"Va, te lo preparo y te lo mando por correo.", "Va, en unos minutos te llega al correo."}
WRITE_PHRASES = {"Va, te lo escribo.", "Déjame escribirlo.", "Ahorita te lo pongo."}


def tool_names(request: ChatRequest) -> set[str]:
    """Las herramientas que se le ofrecieron a Claude en una petición.

    Args:
        request: Petición de conversación.

    Returns:
        Sus nombres. Ejemplo:
        `{"forget_memory", "move_on_screen", "look_through_camera", "web_search"}`.
    """
    return {tool.name for tool in request.tools or []}


def sent_to_claude(request: ChatRequest) -> str:
    """Todo lo que vio Claude en una petición, como texto, para buscar notas en él.

    Args:
        request: Petición de conversación.

    Returns:
        La petición en JSON. Ejemplo:
        `'{"purpose":"conversation","model":"claude-haiku-5-5","messages":[...],...}'`.
    """
    return request.model_dump_json()


async def answer_photos(screen: Screen, count: int) -> None:
    """Responde, como la interfaz, las fotos que pida el servidor.

    Args:
        screen: Pantalla con la cámara.
        count: Cuántas fotos responder. Ejemplo: `1`.
    """
    for index in range(1, count + 1):
        request = await screen.wait_for("photo_request", index)
        screen.send(PhotoResponse(request_id=request.request_id, data_url=PHOTO))


# ---------------------------------------------------------------- qué herramientas se ofrecen


async def test_ordinary_message_offers_the_everyday_tools(nova, claude) -> None:
    """Un mensaje común ofrece olvidar, moverse, mirar y buscar."""
    screen = await nova()
    screen.send(ChatRequestMessage(text="hola, ¿cómo vas?"))
    await screen.wait_for("done")

    assert tool_names(claude.requests[0]) == {"forget_memory", "move_on_screen", "look_through_camera", "web_search"}


async def test_gesture_does_not_offer_the_camera(nova, claude) -> None:
    """Al reaccionar a un gesto no se ofrece la cámara: el gesto ya trae lo que vio."""
    screen = await nova()
    screen.send(GestureRequest(name="thumbs_up"))
    await screen.wait_for("done")

    assert "look_through_camera" not in tool_names(claude.requests[0])


async def test_browser_tool_only_from_the_extension_panel(nova, claude) -> None:
    """Usar el navegador solo se ofrece desde el panel de la extensión."""
    screen = await nova()
    screen.send(ChatRequestMessage(text="hola"))
    await screen.wait_for("done")
    screen.send(ChatRequestMessage(text="¿qué dice esta página?", browser_on=True))
    await screen.wait_for("done", 2)

    assert "use_browser" not in tool_names(claude.requests[0])
    assert "use_browser" in tool_names(claude.requests[1])
    # Desde el panel, Nova sabe que vive junto a la página.
    assert "side panel right next to the web page" in sent_to_claude(claude.requests[1])


# ---------------------------------------------------------------- lo que decide el código


async def test_asking_to_look_takes_the_photo_before_asking_claude(nova, claude) -> None:
    """Pedirle que mire toma la foto antes de preguntarle a Claude."""
    screen = await nova()
    claude.script("[[happy:0.4]] Te ves bien.")

    screen.send(ChatRequestMessage(text="Nova, mira esto", camera_on=True))
    await screen.wait_for("photo_request")
    assert claude.requests == []

    await answer_photos(screen, 1)
    await screen.wait_for("done")
    assert len(claude.requests) == 1
    assert PHOTO in sent_to_claude(claude.requests[0])
    assert screen.text().startswith("A ver... ")


async def test_introducing_someone_looks_and_asks_to_greet_them(nova, claude) -> None:
    """Presentarle a alguien toma la foto y le pide a Claude que salude."""
    screen = await nova()

    screen.send(ChatRequestMessage(text="te presento a Mia", camera_on=True))
    await answer_photos(screen, 1)
    await screen.wait_for("done")

    assert "He is introducing you to someone in this photo" in sent_to_claude(claude.requests[0])


async def test_farewell_hides_nova_after_answering(nova, claude) -> None:
    """Despedirse le pide una despedida corta y la oculta después de hablar."""
    screen = await nova()
    claude.script("[[happy:0.3]] Va, descansa.")

    screen.send(ChatRequestMessage(text="gracias, ya es todo"))
    await screen.wait_for("done")

    assert "He is saying goodbye for now" in sent_to_claude(claude.requests[0])
    kinds = screen.kinds()
    assert kinds.index("token") < kinds.index("move") < kinds.index("done")
    assert screen.of_type("move")[-1].place == "hide"


async def test_a_question_is_never_a_farewell(nova, claude) -> None:
    """Una pregunta nunca cuenta como despedida."""
    screen = await nova()
    screen.send(ChatRequestMessage(text="buenas noches, ¿cómo estás?"))
    await screen.wait_for("done")

    assert "He is saying goodbye" not in sent_to_claude(claude.requests[0])
    assert screen.of_type("move") == []


async def test_learning_the_voice_by_text_explains_it_needs_the_microphone(nova, claude) -> None:
    """Pedir por escrito que aprenda mi voz le explica que solo se puede con el micrófono."""
    screen = await nova()
    screen.send(ChatRequestMessage(text="apréndete mi voz"))
    await screen.wait_for("done")

    assert "You can only learn it when he asks out loud" in sent_to_claude(claude.requests[0])


async def test_moving_does_not_cut_what_she_is_saying(nova, claude, voice) -> None:
    """Moverse no corta lo que Nova está diciendo."""
    screen = await nova()
    claude.script("[[move: top_left]] Ya me quité, ", "¿así está mejor?")

    screen.send(ChatRequestMessage(text="quítate tantito"))
    await screen.wait_for("done")

    assert screen.of_type("move")[0].place == "top_left"
    # Siguió hablando después de moverse, y como habló, no hace falta la frase fija.
    assert screen.text().strip() == "Ya me quité, ¿así está mejor?"
    assert len(claude.requests) == 1
