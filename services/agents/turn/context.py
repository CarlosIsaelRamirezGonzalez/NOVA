"""Las notas de sistema de cada turno: lo que el modelo necesita saber para responder este mensaje."""

from pydantic import BaseModel

from services.agents.turn.channel import TurnInput
from services.agents.turn.notes import (
    BRIDGE_CONTEXT,
    BROWSER_CONTEXT,
    CAMERA_OFF_CONTEXT,
    CAMERA_ON_CONTEXT,
    FAREWELL_NOTE,
    TURN_REMINDER,
    voice_note,
)


class TurnContext(BaseModel):
    """Lo que se sabe al empezar un turno, además de lo que pedí.

    Attributes:
        time_note: La hora y cuánto pasó desde mi último mensaje.
        recollections: Lo que recordó para este mensaje.
        mood: Lo que aún siente.
        interruptions: Si la han interrumpido seguido.
        visual: Lo que ha notado de cómo me veo.
        surroundings: Lo que vio por su cuenta en las últimas horas.
        browser: Si puede usar mi navegador en este turno.
        farewell: Si me estoy despidiendo.
    """

    time_note: str
    recollections: str | None = None
    mood: str | None = None
    interruptions: str | None = None
    visual: str | None = None
    surroundings: str | None = None
    browser: bool = False
    farewell: bool = False


def turn_notes(turn: TurnInput, known: TurnContext) -> str:
    """Junta las notas de sistema de este turno.

    Args:
        turn: Lo que se pidió.
        known: Lo que se sabe al empezar.

    Returns:
        Las notas, separadas por líneas en blanco. Ejemplo:
        `"Current local date and time, ...\\n\\nCarlos's camera is off, ...\\n\\nBefore you ..."`.

    """
    browser_note = None
    if known.browser and not turn.is_gesture:
        browser_note = BROWSER_CONTEXT if turn.from_panel else BRIDGE_CONTEXT
    notes = [
        known.time_note,
        known.recollections,
        # Lo que aún siente, para que influya en su respuesta, y el estado real de la cámara.
        known.mood,
        known.interruptions,
        CAMERA_ON_CONTEXT if turn.camera_on else CAMERA_OFF_CONTEXT,
        voice_note(turn.text, turn.spoken, turn.voice),
        known.visual,
        known.surroundings,
        browser_note,
        TURN_REMINDER,
        FAREWELL_NOTE if known.farewell else None,
    ]
    return "\n\n".join(note for note in notes if note)
