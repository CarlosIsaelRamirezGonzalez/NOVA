"""El micrófono de la Mac: a qué pantalla sigue, el saludo al llamarla y los turnos por voz.

Hablan con el servidor como lo hace la interfaz, con Claude y ElevenLabs simulados: no gastan API ni
necesitan red.
"""

import asyncio
from itertools import pairwise

import numpy as np

from services.schemas import ListenRequest, MicGateRequest
from tests.helpers import wait_until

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


# ---------------------------------------------------------------- micrófono (Mac)


async def test_microphone_follows_the_screen_that_turned_it_on(mac_nova) -> None:
    """El micrófono sigue a la pantalla que lo encendió y se apaga si se cierra."""
    connect, listening = mac_nova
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
    """Decir solo "Nova" da un saludo que no se repite, y el audio de uno ya dicho se reusa."""
    connect, listening = mac_nova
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
    """Lo que se dice al micrófono aparece en el chat y Nova responde sin oírse a sí misma."""
    connect, listening = mac_nova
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
