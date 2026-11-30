"""Comportamiento del servidor de Nova visto desde la interfaz.

Fijan lo que hoy hace `server.py` para poder reorganizarlo sin cambiar nada de lo que ve la
interfaz. Claude y ElevenLabs están simulados: no gastan API ni necesitan red.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from server import NovaServer
from services.agents.browser_service import BrowserAgent
from services.schemas import (
    BrainRequest,
    BrowseResult,
    BrowserAction,
    BrowserResultRequest,
    CalmRequest,
    ChatRequestMessage,
    GestureRequest,
    InterruptRequest,
    ListenRequest,
    MicGateRequest,
    PhotoResponse,
    ServerFeatures,
    UsageRequest,
)
from tests.helpers import WEB_FEATURES, FakeClaude, FakeVoice, Hold, Screen, make_config, wait_until

BUSY = "Sigo respondiendo el turno anterior."
INVALID = "Mensaje vacío o demasiado largo."
TURN_FAILED = "No pude responder. Revisa los registros del servidor."
GREETINGS = {
    "¿Qué pasó?",
    "Hola, ¿qué tal?",
    "Aquí estoy.",
    "Te escucho.",
    "Dime.",
    "¿Qué onda?",
    "Hola, aquí ando.",
    "Hola, ¿cómo te puedo ayudar?",
}
PHOTO = "data:image/jpeg;base64,AAAA"
# Un momento para confirmar que algo NO pasa.
QUIET_SECONDS = 0.2

Connect = Callable[[], Awaitable[Screen]]


async def start_server(server: NovaServer) -> AsyncIterator[tuple[NovaServer, Connect]]:
    """Arranca un servidor, da una forma de abrir pantallas y al final cierra todo.

    Args:
        server: Servidor ya construido.

    Yields:
        El servidor y la función que abre una pantalla nueva.
    """
    await server.start()
    screens: list[Screen] = []

    async def connect() -> Screen:
        """Abre una pantalla y espera el estado inicial."""
        screen = Screen()
        screen.task = asyncio.create_task(server.serve(screen, screen.messages()))
        screens.append(screen)
        # Lo último del saludo inicial es el ánimo actual.
        await screen.wait_for("emotion")
        return screen

    yield server, connect
    for screen in screens:
        if not screen.closed:
            screen.close()
    await asyncio.gather(*(screen.task for screen in screens if screen.task), return_exceptions=True)
    await server.stop()


@pytest.fixture
async def nova(tmp_path: Path, claude: FakeClaude, voice: FakeVoice) -> AsyncIterator[tuple[NovaServer, Connect]]:
    """Servidor como el de la web: sin micrófono, escritorio ni caras."""
    async for value in start_server(NovaServer(make_config(tmp_path), WEB_FEATURES)):
        yield value


class FakeListening:
    """Micrófono falso: registra lo que le pide el servidor y deja simular lo que se oye."""

    instances: list["FakeListening"] = []

    def __init__(self, wake_model_path: Path, whisper_model_path: Path, on_state, on_text, on_wake) -> None:
        """Guarda las funciones con las que avisaría el micrófono real.

        Args:
            wake_model_path: No se usa.
            whisper_model_path: No se usa.
            on_state: Avisa un cambio de estado.
            on_text: Avisa una petición transcrita.
            on_wake: Avisa que la llamaron.
        """
        self.on_state = on_state
        self.on_text = on_text
        self.on_wake = on_wake
        self.calls: list[str] = []
        self.sounds = None
        FakeListening.instances.append(self)

    def start(self) -> None:
        """Simula encender el micrófono."""
        self.calls.append("start")

    def stop(self) -> None:
        """Simula apagarlo."""
        self.calls.append("stop")

    def set_gate(self, is_open: bool) -> None:
        """Simula abrir o cerrar el paso del audio.

        Args:
            is_open: Si se puede escuchar.
        """
        self.calls.append(f"gate:{is_open}")

    def start_conversation(self) -> None:
        """Simula seguir oyendo sin volver a decir "Nova"."""
        self.calls.append("start_conversation")

    def end_conversation(self) -> None:
        """Simula terminar la plática."""
        self.calls.append("end_conversation")


@pytest.fixture
async def mac_nova(
    tmp_path: Path, claude: FakeClaude, voice: FakeVoice, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[NovaServer, Connect, FakeListening]]:
    """Servidor con micrófono, como en la Mac, pero con el micrófono simulado."""
    import services.voice.listening_service as listening_module

    FakeListening.instances.clear()
    monkeypatch.setattr(listening_module, "ListeningService", FakeListening)
    features = ServerFeatures(microphone=True, desktop=False, faces=False, semantic_search=False, vault=False)
    async for server, connect in start_server(NovaServer(make_config(tmp_path), features)):
        yield server, connect, FakeListening.instances[-1]


# ---------------------------------------------------------------- conexión


async def test_connect_sends_capabilities_then_history_then_mood(nova) -> None:
    _, connect = nova
    screen = await connect()

    assert screen.kinds() == ["capabilities", "history", "emotion"]
    capabilities = screen.received[0]
    assert (capabilities.microphone, capabilities.desktop, capabilities.faces) == (False, False, False)


async def test_invalid_messages_are_rejected_without_reaching_claude(nova, claude) -> None:
    _, connect = nova
    screen = await connect()

    screen.send('{"type": "chat", "text": "   "}')
    screen.send('{"type": "nope"}')
    screen.send("no es json")

    await screen.wait_for("error", 3)
    assert {event.message for event in screen.of_type("error")} == {INVALID}
    assert claude.requests == []


# ---------------------------------------------------------------- un turno


async def test_chat_streams_emotion_text_and_audio_then_done(nova, claude, voice) -> None:
    _, connect = nova
    screen = await connect()
    claude.script("[[happy:0.6]] Hola, ", "¿cómo estás?")

    screen.send(ChatRequestMessage(text="hola"))
    await screen.wait_for("done")

    # El espacio tras la etiqueta de emoción llega tal cual; la interfaz no lo muestra.
    assert screen.text() == " Hola, ¿cómo estás?"
    kinds = screen.kinds()[3:]
    # La emoción llega antes que las palabras, y el turno cierra con `done`.
    assert kinds.index("emotion") < kinds.index("token")
    assert kinds[-1] == "done"
    assert any(component["name"] == "happy" for component in screen.of_type("emotion")[-1].components)
    # Cada oración se convierte en voz, en orden.
    assert [audio.decode() for audio in screen.audio] == [f"MP3:{text}" for text in voice.spoken]
    assert "".join(voice.spoken).replace(" ", "") == "Hola,¿cómoestás?"
    assert '"hola"' in claude.requests[0].model_dump_json()


async def test_conversation_is_remembered_for_the_next_screen(nova, claude) -> None:
    _, connect = nova
    first = await connect()
    claude.script("[[happy:0.4]] ¡Qué gusto!")
    first.send(ChatRequestMessage(text="me fue bien hoy"))
    await first.wait_for("done")

    second = await connect()

    history = second.of_type("history")[0].messages
    assert [(item["role"], item["text"]) for item in history][-2:] == [
        ("user", "me fue bien hoy"),
        ("assistant", "¡Qué gusto!"),
    ]


async def test_api_failure_reports_error_and_frees_nova(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    claude.script("Empiezo ", RuntimeError("la API falló"))

    screen.send(ChatRequestMessage(text="hola"))
    error = await screen.wait_for("error")
    assert error.message == TURN_FAILED

    claude.script("Ya volví.")
    screen.send(ChatRequestMessage(text="¿sigues ahí?"))
    await screen.wait_for("done")
    assert "Ya volví." in screen.text()


# ---------------------------------------------------------------- un turno a la vez


async def test_second_message_while_busy_is_refused_but_other_requests_are_served(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    hold = Hold()
    claude.script("Déjame pensar ", hold, "listo.")

    screen.send(ChatRequestMessage(text="primera"))
    await asyncio.wait_for(hold.reached.wait(), 3)

    screen.send(ChatRequestMessage(text="segunda"))
    assert (await screen.wait_for("error")).message == BUSY
    # Ver el cerebro y los gastos no dependen de la conversación.
    screen.send(BrainRequest())
    screen.send(UsageRequest())
    await screen.wait_for("brain")
    await screen.wait_for("usage")
    # Un gesto con Nova ocupada se ignora en silencio.
    screen.send(GestureRequest(name="thumbs_up"))
    await asyncio.sleep(QUIET_SECONDS)
    assert screen.of_type("gesture_reaction") == []
    assert len(screen.of_type("error")) == 1

    hold.release()
    await screen.wait_for("done")
    assert len(claude.requests) == 1


async def test_interrupt_stops_the_turn_and_frees_nova(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    hold = Hold()
    claude.script("[[happy:0.5]] Te cuento ", hold, "algo largo.")

    screen.send(ChatRequestMessage(text="cuéntame"))
    await asyncio.wait_for(hold.reached.wait(), 3)
    screen.send(InterruptRequest())

    await screen.wait_for("interrupted")
    await wait_until(lambda: hold.cancelled, "que Claude deje de escribir")
    # Después del corte llega cómo reaccionó.
    kinds = screen.kinds()
    assert "emotion" in kinds[kinds.index("interrupted"):]
    assert screen.of_type("done") == []

    claude.script("Va, te escucho.")
    screen.send(ChatRequestMessage(text="perdón"))
    await screen.wait_for("done")


async def test_closing_the_screen_mid_answer_stops_spending(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    hold = Hold()
    claude.script("Empiezo ", hold, "y sigo.")

    screen.send(ChatRequestMessage(text="hola"))
    await asyncio.wait_for(hold.reached.wait(), 3)
    screen.close()

    await asyncio.wait_for(screen.task, 3)
    assert hold.cancelled


# ---------------------------------------------------------------- herramientas


async def test_photo_requested_by_claude_waits_for_the_right_photo(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    claude.script("[[photo]]")
    claude.script("[[happy:0.5]] Te ves muy bien.")

    screen.send(ChatRequestMessage(text="hola", camera_on=True))
    request = await screen.wait_for("photo_request")
    assert request.ambient is False

    # Una foto con otro identificador no es la que se espera.
    screen.send(PhotoResponse(request_id="otra", data_url=PHOTO))
    await asyncio.sleep(QUIET_SECONDS)
    assert len(claude.requests) == 1

    screen.send(PhotoResponse(request_id=request.request_id, data_url=PHOTO))
    await screen.wait_for("done")
    assert len(claude.requests) == 2
    assert PHOTO in claude.requests[1].model_dump_json()
    assert "Te ves muy bien." in screen.text()


async def test_browser_action_goes_to_the_screen_and_its_result_comes_back(
    nova, claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, connect = nova
    screen = await connect()
    results: list[BrowserResultRequest] = []

    async def fake_run(_agent: BrowserAgent, task: str, execute) -> BrowseResult:
        """Hace un solo paso en el navegador, como lo haría Sonnet."""
        results.append(await execute(BrowserAction(name="navigate", url="https://ejemplo.com")))
        return BrowseResult(status="done", summary="Abrí ejemplo.com")

    monkeypatch.setattr(BrowserAgent, "run", fake_run)
    claude.script("[[browse: abre ejemplo.com]]")
    claude.script("Listo, ya está abierto.")

    screen.send(ChatRequestMessage(text="abre ejemplo.com", browser_on=True))
    action = await screen.wait_for("browser_action")
    assert action.action["name"] == "navigate"

    screen.send(BrowserResultRequest(request_id=action.request_id, ok=True, text="Página abierta"))
    await screen.wait_for("done")

    assert results[0].ok and results[0].text == "Página abierta"
    kinds = screen.kinds()
    assert kinds.index("browse_start") < kinds.index("browser_action") < kinds.index("browse_done")
    assert "Listo, ya está abierto." in screen.text()


async def test_move_reaches_every_screen_but_the_answer_only_one(nova, claude) -> None:
    _, connect = nova
    talking = await connect()
    floating = await connect()
    claude.script("[[move: top_left]]")

    talking.send(ChatRequestMessage(text="muévete a la esquina"))
    await talking.wait_for("done")
    await floating.wait_for("move")

    assert talking.of_type("move")[0].place == "top_left"
    assert floating.of_type("move")[0].place == "top_left"
    assert floating.of_type("token") == [] and floating.of_type("done") == []
    # Si no dijo nada, confirma con una frase.
    assert talking.text().strip()


# ---------------------------------------------------------------- gestos y ánimo


async def test_gesture_reaction_has_a_cooldown(nova, claude) -> None:
    _, connect = nova
    screen = await connect()
    claude.script("[[happy:0.7]] ¡Gracias!")

    screen.send(GestureRequest(name="thumbs_up"))
    await screen.wait_for("done")
    screen.send(GestureRequest(name="thumbs_up"))
    await asyncio.sleep(QUIET_SECONDS)

    assert len(screen.of_type("gesture_reaction")) == 1
    assert len(claude.requests) == 1


async def test_calm_clears_the_mood(nova) -> None:
    _, connect = nova
    screen = await connect()

    screen.send(CalmRequest())
    calm = await screen.wait_for("emotion", 2)

    assert calm.components == []


# ---------------------------------------------------------------- micrófono (Mac)


async def test_microphone_follows_the_screen_that_turned_it_on(mac_nova) -> None:
    _, connect, listening = mac_nova
    screen = await connect()
    assert screen.of_type("capabilities")[0].microphone is True

    screen.send(ListenRequest(enabled=True))
    await wait_until(lambda: "start" in listening.calls, "que encienda el micrófono")
    screen.send(MicGateRequest(open=False, camera_on=False))
    await wait_until(lambda: "gate:False" in listening.calls, "que cierre el paso del audio")

    # Al cerrarse la única pantalla, el micrófono no se queda encendido.
    screen.close()
    await asyncio.wait_for(screen.task, 3)
    await wait_until(lambda: listening.calls[-1] == "stop", "que apague el micrófono")


async def test_saying_nova_alone_gets_a_saved_greeting(mac_nova, voice) -> None:
    _, connect, listening = mac_nova
    screen = await connect()
    screen.send(ListenRequest(enabled=True))
    await wait_until(lambda: "start" in listening.calls, "que encienda el micrófono")

    listening.on_wake()
    await screen.wait_for("done")

    kinds = screen.kinds()[3:]
    assert kinds[:3] == ["greeting", "emotion", "token"]
    assert screen.text() in GREETINGS
    assert screen.audio == [f"MP3:{screen.text()}".encode()]

    # Nunca repite el saludo anterior, y uno ya dicho sale del audio guardado: con ocho saludos
    # posibles, nueve llamadas obligan a repetir alguno sin volver a pedir su voz.
    for count in range(2, 10):
        listening.on_wake()
        await screen.wait_for("done", count)
    greetings = [event.text for event in screen.of_type("token")]
    assert all(before != after for before, after in pairwise(greetings))
    assert len(voice.spoken) == len(set(greetings)) < len(greetings)


async def test_spoken_request_shows_what_was_heard_and_answers(mac_nova, claude) -> None:
    _, connect, listening = mac_nova
    screen = await connect()
    screen.send(ListenRequest(enabled=True))
    await wait_until(lambda: "start" in listening.calls, "que encienda el micrófono")
    claude.script("[[neutral]] Son las cinco.")

    listening.on_text("¿qué hora es?", np.zeros(16000, dtype=np.float32))
    await screen.wait_for("done")

    assert screen.of_type("heard")[0].text == "¿qué hora es?"
    assert "Son las cinco." in screen.text()
    # Mientras responde no se oye a sí misma.
    assert "gate:False" in listening.calls
