"""Los gestos de la mano que Nova reconoce: qué se le dice al modelo y qué siente al verlos."""

from services.schemas import EmotionComponent, Gesture

# Qué se le dice al modelo de cada gesto y qué siente Nova en el instante en que lo ve.
GESTURES: tuple[tuple[Gesture, str, tuple[EmotionComponent, ...], str], ...] = (
    (
        "middle_finger",
        "Carlos just flipped you off with his middle finger at the camera, without saying a word.",
        # Le hace gracia más de lo que le molesta: está para mí, y la cámara también se equivoca.
        (EmotionComponent(name="surprised", intensity=0.3),),
        "(Le enseñaste el dedo de en medio)",
    ),
    (
        "thumbs_up",
        "Carlos just gave you a thumbs up at the camera, without saying a word.",
        (EmotionComponent(name="happy", intensity=0.6),),
        "(Le hiciste pulgar arriba)",
    ),
)


def gesture_message(gesture: Gesture) -> str:
    """Describe un gesto para que el modelo reaccione a él.

    Args:
        gesture: Gesto detectado.

    Returns:
        La descripción, entre corchetes para distinguirla de lo que yo escribo. Ejemplo:
        `"[Carlos just gave you a thumbs up at the camera, ... Do not write [[photo]].]"`.


    """
    description = next(text for name, text, _, _ in GESTURES if name == gesture)
    return (
        f"[{description} You noticed it on your own, in the moment. "
        "React out loud in one short, good-humored line, with no reproach. Do not write [[photo]].]"
    )
