"""El servidor visto desde la interfaz: conectarse, un turno, y un turno a la vez.

Hablan con el servidor como lo hace la interfaz, con Claude y ElevenLabs simulados: no gastan API ni
necesitan red.
"""

import asyncio

from services.schemas import (
    BrainRequest,
    ChatRequestMessage,
    GestureRequest,
    InterruptRequest,
    UsageRequest,
)
from tests.helpers import Hold, wait_until

BUSY = "Sigo respondiendo el turno anterior."
INVALID = "Mensaje vacío o demasiado largo."
TURN_FAILED = "No pude responder. Revisa los registros del servidor."
# Un momento para confirmar que algo NO pasa.
QUIET_SECONDS = 0.2


# ---------------------------------------------------------------- conexión


async def test_connect_sends_capabilities_then_history_then_mood(nova) -> None:
    """Al conectarse, la pantalla recibe qué puede hacer el servidor, el chat guardado y el ánimo."""
    connect = nova
    screen = await connect()

    assert screen.kinds() == ["capabilities", "history", "emotion"]
    capabilities = screen.received[0]
    assert (capabilities.microphone, capabilities.desktop, capabilities.faces) == (False, False, False)


async def test_invalid_messages_are_rejected_without_reaching_claude(nova, claude) -> None:
    """Un mensaje vacío, desconocido o que no es JSON se rechaza sin llegar a Claude."""
    connect = nova
    screen = await connect()

    screen.send('{"type": "chat", "text": "   "}')
    screen.send('{"type": "nope"}')
    screen.send("no es json")

    await screen.wait_for("error", 3)
    assert {event.message for event in screen.of_type("error")} == {INVALID}
    assert claude.requests == []


# ---------------------------------------------------------------- un turno


async def test_chat_streams_emotion_text_and_audio_then_done(nova, claude, voice) -> None:
    """Un mensaje recibe la emoción antes que el texto, la voz de cada oración y al final `done`."""
    connect = nova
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
    """Lo platicado se guarda y aparece en el chat de la siguiente pantalla que se abra."""
    connect = nova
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
    """Si la API falla a media respuesta, la pantalla recibe el error y Nova queda libre."""
    connect = nova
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
    """Con Nova respondiendo, otro mensaje se rechaza, pero el cerebro y los gastos se atienden."""
    connect = nova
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
    """Interrumpir corta a Claude, avisa cómo reaccionó Nova y la deja libre."""
    connect = nova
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
    """Cerrar la pantalla a media respuesta corta la llamada a Claude."""
    connect = nova
    screen = await connect()
    hold = Hold()
    claude.script("Empiezo ", hold, "y sigo.")

    screen.send(ChatRequestMessage(text="hola"))
    await asyncio.wait_for(hold.reached.wait(), 3)
    screen.close()

    await asyncio.wait_for(screen.task, 3)
    assert hold.cancelled
