"""Las herramientas de un turno: buscar, olvidar, correo, escribir en otra app y aprender la cara.

Hablan con el servidor como la interfaz, con Claude, ElevenLabs y cada herramienta simulados: ninguna
prueba busca en internet, manda correos ni teclea en la Mac.
"""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from server import NovaServer
from services.agents.report_service import ReportService
from services.agents.web_search_service import WebSearchService
from services.schemas import (
    ChatRequest,
    ChatRequestMessage,
    FaceEnrollment,
    InterruptRequest,
    PhotoResponse,
    ServerFeatures,
    WebSearchResult,
    WriteResult,
)
from tests.helpers import (
    WEB_FEATURES,
    Connect,
    FakeClaude,
    FakeVoice,
    Hold,
    Screen,
    make_config,
    start_server,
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
        count: Cuántas fotos responder. Ejemplo: `3`.
    """
    for index in range(1, count + 1):
        request = await screen.wait_for("photo_request", index)
        screen.send(PhotoResponse(request_id=request.request_id, data_url=PHOTO))


# ---------------------------------------------------------------- herramientas


async def test_search_says_a_phrase_searches_and_answers_from_the_results(
    nova, claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Buscar dice una frase, busca, responde con lo encontrado y lo deja en el historial."""
    screen = await nova()
    queries: list[str] = []

    async def fake_search(_service: WebSearchService, query: str) -> WebSearchResult:
        """Busca sin internet.

        Args:
            _service: El servicio de búsqueda; no se usa.
            query: Qué buscar. Ejemplo: `"clima en Monterrey"`.

        Returns:
            Un resultado fijo.
        """
        queries.append(query)
        return WebSearchResult(text="Hoy hay 32 grados y sol.", sources=["https://clima.example"])

    monkeypatch.setattr(WebSearchService, "search", fake_search)
    claude.script("[[search: clima en Monterrey]]")
    claude.script("[[neutral]] Hace calor, 32 grados.")

    screen.send(ChatRequestMessage(text="¿qué clima hace en Monterrey?"))
    await screen.wait_for("done")

    assert queries == ["clima en Monterrey"]
    assert screen.of_type("search_start")[0].query == "clima en Monterrey"
    assert screen.of_type("search_done")[0].sources == ["https://clima.example"]
    assert screen.of_type("token")[0].text.strip() in SEARCH_PHRASES
    assert "Hoy hay 32 grados y sol." in sent_to_claude(claude.requests[1])

    # Lo encontrado queda en el historial para el siguiente turno.
    screen.send(ChatRequestMessage(text="¿y mañana?"))
    await screen.wait_for("done", 2)
    assert "You searched the web for" in sent_to_claude(claude.requests[2])


async def test_failed_search_tells_claude_not_to_make_things_up(nova, claude, monkeypatch: pytest.MonkeyPatch) -> None:
    """Si la búsqueda falla, se le pide a Claude que no invente."""
    screen = await nova()

    async def failed_search(_service: WebSearchService, query: str) -> None:
        """La búsqueda falla.

        Args:
            _service: El servicio de búsqueda; no se usa.
            query: Qué buscar. Ejemplo: `"dólar hoy"`.
        """
        return None

    monkeypatch.setattr(WebSearchService, "search", failed_search)
    claude.script("[[search: dólar hoy]]")
    claude.script("No pude buscarlo.")

    screen.send(ChatRequestMessage(text="¿a cuánto está el dólar?"))
    await screen.wait_for("done")

    assert screen.of_type("search_done")[0].sources == []
    assert "failed" in sent_to_claude(claude.requests[1])


async def test_forget_erases_and_the_turn_is_not_kept(nova, claude) -> None:
    """Olvidar borra, lo confirma, y el mensaje que lo pedía no queda en el historial."""
    screen = await nova()
    claude.script("[[forget]]")
    claude.script("Listo, ya lo olvidé.")

    screen.send(ChatRequestMessage(text="olvida lo de mi viaje"))
    await screen.wait_for("done")

    assert "Listo, ya lo olvidé." in screen.text()
    assert "You found no saved memory matching that" in sent_to_claude(claude.requests[1])
    # El chat se reemplaza en todas las pantallas, sin el mensaje que pedía olvidar.
    history = screen.of_type("history")[-1]
    assert history.replace is True
    assert all("viaje" not in item["text"] for item in history.messages)

    screen.send(ChatRequestMessage(text="hola"))
    await screen.wait_for("done", 2)
    assert "olvida lo de mi viaje" not in sent_to_claude(claude.requests[2])
    assert "it has been erased" in sent_to_claude(claude.requests[2])


async def test_long_answers_stop_speaking_and_stay_on_screen(nova, claude, voice) -> None:
    """Lo largo deja de leerse en voz alta y se queda en la pantalla."""
    screen = await nova()
    sentence = "Esta es una oración larga para llenar la respuesta con bastante texto. "
    claude.script("[[neutral]] " + sentence * 15)

    screen.send(ChatRequestMessage(text="explícame todo"))
    await screen.wait_for("done")

    assert voice.spoken[-1] == "El resto te lo dejo en la pantalla."
    assert sum(len(text) for text in voice.spoken[:-1]) <= 600
    assert screen.text().count("Esta es una oración") == 15


async def test_interrupted_reply_is_kept_up_to_where_it_got(nova, claude) -> None:
    """Lo que Nova alcanzó a decir antes de que la interrumpiera queda en el historial."""
    screen = await nova()
    hold = Hold()
    claude.script("[[neutral]] Te iba a contar ", hold, "algo más.")

    screen.send(ChatRequestMessage(text="cuéntame"))
    await asyncio.wait_for(hold.reached.wait(), 3)
    screen.send(InterruptRequest())
    await screen.wait_for("interrupted")

    screen.send(ChatRequestMessage(text="perdón, sigue"))
    await screen.wait_for("done")
    seen = sent_to_claude(claude.requests[1])
    assert "Te iba a contar" in seen
    assert "Carlos interrupted you at this point" in seen
    assert "algo más" not in seen


# ---------------------------------------------------------------- correo


async def test_email_report_starts_in_the_background_with_one_phrase(
    tmp_path: Path, claude: FakeClaude, voice: FakeVoice, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El correo se prepara en segundo plano y Nova lo confirma con una frase, sin otra llamada.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_email_report_starts_in_th0")`.
        claude: Claude simulado.
        voice: ElevenLabs simulado.
        monkeypatch: Cambia el arranque del reporte por uno que solo lo anota.
    """
    started: list[tuple[str, str]] = []
    monkeypatch.setattr(ReportService, "start", lambda _self, request, conversation: started.append((request, conversation)))
    config = make_config(tmp_path, gmail_address="nova@example.com", gmail_app_password="test")
    async for _, connect in start_server(NovaServer(config, WEB_FEATURES)):
        screen = await connect()
        claude.script("[[email: investigación de teclados mecánicos]]")

        screen.send(ChatRequestMessage(text="mándame por correo una investigación de teclados"))
        await screen.wait_for("done")

        assert "email_report" in tool_names(claude.requests[0])
        assert started[0][0] == "investigación de teclados mecánicos"
        assert "teclados" in started[0][1]
        # No hace falta otra llamada a Claude: confirma con una frase.
        assert len(claude.requests) == 1
        assert screen.text() in EMAIL_PHRASES

        screen.send(ChatRequestMessage(text="gracias"))
        await screen.wait_for("done", 2)
        assert "You started preparing an email report" in sent_to_claude(claude.requests[1])


# ---------------------------------------------------------------- escribir en otra app (Mac)


@pytest.fixture
async def desktop_nova(
    tmp_path: Path, claude: FakeClaude, voice: FakeVoice, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Connect, list[str]]]:
    """Servidor con escritorio, pero sin teclear de verdad.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_write_only_when_asked_in_0")`.
        claude: Claude simulado.
        voice: ElevenLabs simulado.
        monkeypatch: Cambia el tecleo real por uno que solo lo anota.
    """
    from services.agents.writing_service import DesktopWriter

    written: list[str] = []

    async def fake_write(_writer: DesktopWriter, instructions: str) -> WriteResult:
        """Finge que tecleó en WhatsApp.

        Args:
            _writer: El que teclearía; no se usa.
            instructions: Qué pedí escribir. Ejemplo: `"dile que llego a las cinco"`.

        Returns:
            Que quedó escrito.
        """
        written.append(instructions)
        return WriteResult(status="written", app_name="WhatsApp")

    monkeypatch.setattr(DesktopWriter, "write", fake_write)
    features = ServerFeatures(microphone=False, desktop=True, faces=False, semantic_search=False, vault=False)
    async for _, connect in start_server(NovaServer(make_config(tmp_path), features)):
        yield connect, written


async def test_write_only_when_asked_in_this_message(desktop_nova, claude) -> None:
    """Escribir en otra app se ofrece y se ejecuta solo si lo pido en ese mensaje."""
    connect, written = desktop_nova
    screen = await connect()
    claude.script("[[write: dile que llego a las cinco]]")
    claude.script("Listo, revísalo y mándalo tú.")

    screen.send(ChatRequestMessage(text="escríbele a Mia que llego a las cinco"))
    await screen.wait_for("done")

    assert "write_in_front_app" in tool_names(claude.requests[0])
    assert written == ["dile que llego a las cinco"]
    kinds = screen.kinds()
    assert kinds.index("write_start") < kinds.index("write_done")
    assert screen.of_type("token")[0].text.strip() in WRITE_PHRASES
    assert "You typed it in WhatsApp and did not send it" in sent_to_claude(claude.requests[1])


async def test_write_tag_is_ignored_if_i_did_not_ask_to_write(desktop_nova, claude) -> None:
    """Si no pedí escribir, la etiqueta de escribir se ignora."""
    connect, written = desktop_nova
    screen = await connect()
    claude.script("Claro. [[write: algo]]")

    screen.send(ChatRequestMessage(text="¿cómo estás?"))
    await screen.wait_for("done")

    assert "write_in_front_app" not in tool_names(claude.requests[0])
    assert written == []
    assert screen.of_type("write_start") == []


# ---------------------------------------------------------------- aprender la cara (Mac)


async def test_learning_my_face_takes_three_photos(
    tmp_path: Path, claude: FakeClaude, voice: FakeVoice, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Aprender mi cara toma tres fotos y Claude cuenta cómo le fue.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_learning_my_face_takes_th0")`.
        claude: Claude simulado.
        voice: ElevenLabs simulado.
        monkeypatch: Cambia el modelo de caras por uno que aprende sin modelo.
    """
    from services.context.face_identity_service import FaceIdentityService

    enrolled: list[list[str]] = []

    def fake_enroll(_faces: FaceIdentityService, photos: list[str]) -> FaceEnrollment:
        """Aprende sin modelo.

        Args:
            _faces: El servicio de caras; no se usa.
            photos: Las fotos tomadas. Ejemplo: `["data:image/jpeg;base64,AAAA", ...]` (tres).

        Returns:
            Que la aprendió con todas.
        """
        enrolled.append(photos)
        return FaceEnrollment(status="learned", photos_used=len(photos))

    monkeypatch.setattr(FaceIdentityService, "is_available", property(lambda _self: True))
    monkeypatch.setattr(FaceIdentityService, "enroll", fake_enroll)
    features = ServerFeatures(microphone=False, desktop=False, faces=True, semantic_search=False, vault=False)
    async for _, connect in start_server(NovaServer(make_config(tmp_path), features)):
        screen = await connect()
        claude.script("[[learn_face]]")
        claude.script("Listo, ya me aprendí tu cara.")

        screen.send(ChatRequestMessage(text="apréndete mi cara", camera_on=True))
        await answer_photos(screen, 3)
        await screen.wait_for("done")

        assert "learn_my_face" in tool_names(claude.requests[0])
        assert enrolled == [[PHOTO, PHOTO, PHOTO]]
        assert screen.text().startswith("Va, mírame tantito. ")
        assert "You learned his face from 3 photos" in sent_to_claude(claude.requests[1])
        await asyncio.sleep(QUIET_SECONDS)
