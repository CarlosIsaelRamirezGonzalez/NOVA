"""Separación de las etiquetas que el modelo incluye en sus respuestas."""

import re
from collections.abc import Callable
from typing import get_args

from services.schemas import Emotion, EmotionBlend, EmotionComponent, FilteredText

VALID_EMOTIONS = frozenset(get_args(Emotion))
CALM_EMOTION = "neutral"
PHOTO_TAG = "photo"
FORGET_TAG = "forget"
LEARN_FACE_PATTERN = re.compile(r"\[\[\s*learn_face\s*\]\]", re.IGNORECASE)
DEFAULT_INTENSITY = 1.0

# Admite `[[search: clima en Monterrey]]`; va antes que las emociones por el `:` de su formato.
SEARCH_PATTERN = re.compile(r"\[\[\s*search\s*:\s*([^\[\]]{1,200}?)\s*\]\]", re.IGNORECASE)
MOVE_PATTERN = re.compile(
    r"\[\[\s*move\s*:\s*(away|left|right|up|down|top_left|top_right|bottom_left|bottom_right|center"
    r"|stay|roam|hide|spin|show_back|dance)\s*\]\]",
    re.IGNORECASE,
)
WRITE_PATTERN = re.compile(r"\[\[\s*write\s*:\s*([^\[\]]{1,400}?)\s*\]\]", re.IGNORECASE)
EMAIL_PATTERN = re.compile(r"\[\[\s*email\s*:\s*([^\[\]]{1,1200}?)\s*\]\]", re.IGNORECASE)
BROWSE_PATTERN = re.compile(r"\[\[\s*browse\s*:\s*([^\[\]]{1,800}?)\s*\]\]", re.IGNORECASE)
# Admite `[[sad]]` y mezclas como `[[sad:0.6, worried:0.4]]`.
_COMPONENT = r"[a-zA-Z]+(?:\s*:\s*\d*\.?\d+)?"
TAG_PATTERN = re.compile(rf"\[\[\s*({_COMPONENT}(?:\s*,\s*{_COMPONENT})*)\s*\]\]")
TAG_OPENING = "[["
TAG_CLOSING = "]]"
# Cabe la etiqueta más larga, la del correo, que lleva lo que pedí con sus detalles.
MAX_TAG_LENGTH = 1280


def parse_blend(body: str) -> EmotionBlend | None:
    """Convierte el contenido de una etiqueta en una mezcla de emociones.

    Args:
        body: Texto entre los corchetes. Ejemplo: `"sad:0.6, worried:0.4"`.

    Returns:
        La mezcla, o `None` si no contiene ninguna emoción conocida.
    """
    blend = EmotionBlend()
    recognized = False

    for part in body.split(","):
        # Separa el nombre de la intensidad, que es opcional.
        name, _, raw_intensity = part.partition(":")
        name = name.strip().lower()
        if name not in VALID_EMOTIONS:
            continue
        recognized = True

        # La calma no ocupa lugar en la mezcla: es la ausencia de otras emociones.
        if name == CALM_EMOTION:
            continue
        intensity = float(raw_intensity) if raw_intensity.strip() else DEFAULT_INTENSITY
        blend.components.append(EmotionComponent(name=name, intensity=min(intensity, 1.0)))

    return blend if recognized else None


def _keep_search(result: FilteredText, match: re.Match[str]) -> None:
    """Anota qué buscar; si ya pidió una búsqueda en esta respuesta, se queda la primera.

    Args:
        result: Resultado que se está construyendo.
        match: La etiqueta encontrada.
    """
    result.search_query = result.search_query or match.group(1)


def _keep_learn_face(result: FilteredText, _match: re.Match[str]) -> None:
    """Anota que pidió aprender mi cara.

    Args:
        result: Resultado que se está construyendo.
        _match: La etiqueta encontrada; no lleva contenido.
    """
    result.learn_face_requested = True


def _keep_move(result: FilteredText, match: re.Match[str]) -> None:
    """Anota a dónde moverse; se queda el primer lugar que pidió.

    Args:
        result: Resultado que se está construyendo.
        match: La etiqueta encontrada.
    """
    result.move_place = result.move_place or match.group(1).lower()


def _keep_write(result: FilteredText, match: re.Match[str]) -> None:
    """Anota qué escribir en la app al frente.

    Args:
        result: Resultado que se está construyendo.
        match: La etiqueta encontrada.
    """
    result.write_instructions = result.write_instructions or match.group(1)


def _keep_email(result: FilteredText, match: re.Match[str]) -> None:
    """Anota qué reporte mandar por correo.

    Args:
        result: Resultado que se está construyendo.
        match: La etiqueta encontrada.
    """
    result.email_request = result.email_request or match.group(1)


def _keep_browse(result: FilteredText, match: re.Match[str]) -> None:
    """Anota qué hacer en el navegador.

    Args:
        result: Resultado que se está construyendo.
        match: La etiqueta encontrada.
    """
    result.browse_task = result.browse_task or match.group(1)


# Las etiquetas de herramientas, en el orden en que se revisan. La búsqueda va primero porque su
# formato también podría leerse como una emoción.
TOOL_TAGS: tuple[tuple[re.Pattern[str], Callable[[FilteredText, re.Match[str]], None]], ...] = (
    (SEARCH_PATTERN, _keep_search),
    (LEARN_FACE_PATTERN, _keep_learn_face),
    (MOVE_PATTERN, _keep_move),
    (WRITE_PATTERN, _keep_write),
    (EMAIL_PATTERN, _keep_email),
    (BROWSE_PATTERN, _keep_browse),
)


def strip_tags(text: str) -> str:
    """Quita las etiquetas de un texto ya completo, por ejemplo para mostrarlo en el historial.

    Args:
        text: Respuesta guardada, con sus etiquetas. Ejemplo: `"[[happy]] ¡Claro que sí!"`.

    Returns:
        El texto sin etiquetas de control. Ejemplo: `"¡Claro que sí!"`.
    """
    tag_filter = EmotionTagFilter()
    return (tag_filter.feed(text).text + tag_filter.flush()).strip()


class EmotionTagFilter:
    """Separa `[[emoción]]`, `[[photo]]`, `[[forget]]`, `[[search: ...]]`, `[[write: ...]]`, `[[email: ...]]` y `[[browse: ...]]`, aunque lleguen en varios tokens."""

    def __init__(self) -> None:
        """Inicia sin texto pendiente."""
        self.pending = ""

    def feed(self, token: str) -> FilteredText:
        """Procesa un token nuevo.

        Args:
            token: Fragmento de texto recibido del modelo. Ejemplo: `"Listo [[sa"`.

        Returns:
            El texto que ya se puede liberar y las mezclas encontradas.
        """
        self.pending += token
        result = FilteredText()

        while self.pending:
            start = self.pending.find(TAG_OPENING)

            # Sin apertura de etiqueta: se libera todo menos un posible "[" a medias.
            if start == -1:
                held = 1 if self.pending.endswith("[") else 0
                cut = len(self.pending) - held
                result.text += self.pending[:cut]
                self.pending = self.pending[cut:]
                break

            # Libera lo anterior a la apertura y analiza desde ahí.
            result.text += self.pending[:start]
            self.pending = self.pending[start:]

            # Las herramientas llevan texto libre, no una lista de emociones.
            if self._take_tool_tag(result):
                continue

            match = TAG_PATTERN.match(self.pending)

            # Etiqueta completa: se retira del texto; si es desconocida, se descarta.
            if match:
                self._apply_tag(match.group(1), result)
                self.pending = self.pending[match.end() :]
                continue

            # Se cerró sin formato válido, o nunca cerrará: era texto normal.
            if TAG_CLOSING in self.pending or len(self.pending) > MAX_TAG_LENGTH:
                result.text += self.pending[: len(TAG_OPENING)]
                self.pending = self.pending[len(TAG_OPENING) :]
                continue

            # Etiqueta aún incompleta: se espera al siguiente token.
            break

        return result

    def _take_tool_tag(self, result: FilteredText) -> bool:
        """Si lo pendiente empieza con la etiqueta de una herramienta, la anota y la retira.

        Args:
            result: Resultado que se está construyendo.

        Returns:
            Si había una. Ejemplo: `True` para `"[[search: clima en Monterrey]] ok"`.
        """
        for pattern, keep in TOOL_TAGS:
            match = pattern.match(self.pending)
            if match:
                keep(result, match)
                self.pending = self.pending[match.end() :]
                return True
        return False

    @staticmethod
    def _apply_tag(body: str, result: FilteredText) -> None:
        """Registra el contenido de una etiqueta en el resultado.

        Args:
            body: Texto entre los corchetes. Ejemplo: `"photo"`.
            result: Resultado que se está construyendo.
        """
        tag = body.strip().lower()
        if tag == PHOTO_TAG:
            result.photo_requested = True
            return
        if tag == FORGET_TAG:
            result.forget_requested = True
            return

        blend = parse_blend(body)
        if blend is not None:
            result.blends.append(blend)

    def flush(self) -> str:
        """Libera lo pendiente al terminar la respuesta.

        Returns:
            El texto retenido que resultó no ser una etiqueta. Ejemplo: `"[[sa"` si la
            respuesta terminó a media etiqueta.
        """
        text = self.pending
        self.pending = ""
        return text
