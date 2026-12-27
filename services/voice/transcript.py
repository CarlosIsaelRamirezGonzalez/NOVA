"""Lo que transcribe Whisper, limpio: sin el "Oye Nova" del inicio y sin lo que inventa con el silencio."""

import re

# Whisper reconoce mejor el nombre si se lo anticipan.
# Con las órdenes de ejemplo, Whisper deja de confundirlas: sin ellas, "muévete" salía "muy bien".
# "Mira" no va: una vez lo inventó donde no se dijo, y encendería la cámara sin que lo pida.
WHISPER_HINT = (
    "Conversación con Nova, una asistente mexicana. Frases comunes: Nova, ya vete. Ya es todo. "
    "Adiós. Nos vemos. Muévete. Quédate quieta. Desaparece."
)
# Whisper inventa estas frases cuando en realidad no se dijo nada.
PHANTOM_PHRASES = ("gracias por ver", "suscríbete", "subtítulos", "amara.org", "[música]", "(música)")
# Whisper escribe "Nova" de varias formas; se quita la frase del inicio para quedarse con la petición.
WAKE_IN_TEXT = re.compile(
    r"^\W*(?:(?:oye|hoy|y)\b[\s,]*(?:es\s+|en\s+)?)?(?:no\s?va|nueva|nova)\b[\s.,:;!?¡¿-]*",
    re.IGNORECASE,
)
# En plena conversación solo se quita si es claro: "hoy no va a llover" es una frase normal.
CLEAR_WAKE_IN_TEXT = re.compile(r"^\W*(?:oye\b[\s,]*)?nova\b[\s.,:;!?¡¿-]*", re.IGNORECASE)


def is_phantom(text: str) -> bool:
    """Reconoce una transcripción vacía o inventada a partir de silencio o ruido.

    Args:
        text: Texto transcrito. Ejemplo: `" Gracias por ver el video."`.

    Returns:
        Si hay que descartarla, para no gastar un turno en algo que no se dijo. Ejemplo: `True`
        para `" Gracias por ver el video."` o `"..."`; `False` para `"¿Qué hora es?"`.
    """
    clean = text.strip().lower()
    has_letters = any(character.isalpha() for character in clean)
    return not has_letters or any(phrase in clean for phrase in PHANTOM_PHRASES)


def remove_wake_phrase(text: str) -> str | None:
    """Quita "Oye Nova" del inicio de una transcripción.

    Args:
        text: Lo que transcribió Whisper. Ejemplo: `"Oye Nova, ¿qué hora es?"`.

    Returns:
        La petición, o `None` si en realidad decía "oye, no va a...", que Vosk confunde con la frase.
        Ejemplo: `"¿qué hora es?"` para `"Oye Nova, ¿qué hora es?"`; `None` para
        `"Oye, no va a llover"`.
    """
    match = WAKE_IN_TEXT.match(text)
    if not match:
        return text.strip()
    rest = text[match.end() :]
    return None if rest.lower().startswith("a ") else rest.strip()
