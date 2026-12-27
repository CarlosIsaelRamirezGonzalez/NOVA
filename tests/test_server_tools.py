"""Lo que el servidor reparte en un turno: fotos, el navegador, moverse, gestos y calmar.

Hablan con el servidor como lo hace la interfaz, con Claude y ElevenLabs simulados: no gastan API ni
necesitan red.
"""

import asyncio

import pytest

from services.agents.browser_service import BrowserAgent
from services.schemas import (
    BrowserAction,
    BrowseResult,
    BrowserResultRequest,
    CalmRequest,
    ChatRequestMessage,
    GestureRequest,
    PhotoResponse,
)

PHOTO = "data:image/jpeg;base64,AAAA"
# Un momento para confirmar que algo NO pasa.
QUIET_SECONDS = 0.2


# ---------------------------------------------------------------- herramientas


async def test_photo_requested_by_claude_waits_for_the_right_photo(nova, claude) -> None:
    """Si Claude pide una foto, se espera la que trae su identificador y responde viéndola."""
    connect = nova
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
    """Una acción del navegador va a la pantalla, y lo que pasó vuelve al agente."""
    connect = nova
    screen = await connect()
    results: list[BrowserResultRequest] = []

    async def fake_run(_agent: BrowserAgent, task: str, execute) -> BrowseResult:
        """Hace un solo paso en el navegador, como lo haría Sonnet.

        Args:
            _agent: El agente del navegador; no se usa.
            task: La tarea pedida. Ejemplo: `"abre ejemplo.com"`.
            execute: Manda cada acción a la extensión.

        Returns:
            Cómo terminó.
        """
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
    """Moverse llega a todas las pantallas; la respuesta, solo a la que habló."""
    connect = nova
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
    """Reaccionar a un gesto tiene una espera: el segundo seguido se ignora."""
    connect = nova
    screen = await connect()
    claude.script("[[happy:0.7]] ¡Gracias!")

    screen.send(GestureRequest(name="thumbs_up"))
    await screen.wait_for("done")
    screen.send(GestureRequest(name="thumbs_up"))
    await asyncio.sleep(QUIET_SECONDS)

    assert len(screen.of_type("gesture_reaction")) == 1
    assert len(claude.requests) == 1


async def test_calm_clears_the_mood(nova) -> None:
    """Calmar borra el ánimo de inmediato."""
    connect = nova
    screen = await connect()

    screen.send(CalmRequest())
    calm = await screen.wait_for("emotion", 2)

    assert calm.components == []
