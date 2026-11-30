"""Lo que ve Nova: fotos, caras, lo que nota de cómo me veo y los vistazos por su cuenta."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

from services.schemas.common import GlanceKind, PhotoStatus


class VisualObservation(BaseModel):
    """Lo que se puede guardar de una foto. Son valores fijos a propósito: no existe un campo
    donde quepan peso, cuerpo, piel, edad, salud o estado de ánimo.

    Attributes:
        person_count: Cuántas personas se ven.
        top_type: Prenda superior.
        top_color: Color principal de esa prenda.
        headwear: Qué lleva en la cabeza.
        glasses: Si usa lentes.
        hair_length: Largo del cabello.
        facial_hair: Vello facial.
    """

    model_config = ConfigDict(extra="forbid")

    person_count: int
    top_type: Literal["t_shirt", "shirt", "polo", "hoodie", "sweater", "jacket", "tank_top", "other", "unknown"]
    top_color: Literal[
        "black", "white", "gray", "blue", "red", "green", "yellow", "orange", "purple", "pink",
        "brown", "beige", "patterned", "unknown",
    ]
    headwear: Literal["none", "cap", "beanie", "hood", "other", "unknown"]
    glasses: Literal["yes", "no", "unknown"]
    hair_length: Literal["shaved", "short", "medium", "long", "unknown"]
    facial_hair: Literal["none", "stubble", "beard", "mustache", "unknown"]


class FaceDetection(BaseModel):
    """Una cara encontrada en una imagen.

    Attributes:
        box: Rectángulo: izquierda, arriba, derecha y abajo.
        score: Confianza del detector.
        points: Ojos, nariz y comisuras.
    """

    box: list[float]
    score: float
    points: list[list[float]]


class FaceCheck(BaseModel):
    """Resultado de buscarme en una foto.

    Attributes:
        face_count: Cuántas caras hay.
        carlos_present: Si una de ellas es la mía.
    """

    face_count: int
    carlos_present: bool


class FaceEnrollment(BaseModel):
    """Resultado de aprender mi cara.

    Attributes:
        status: Si la aprendió o por qué no.
        photos_used: Cuántas fotos sirvieron.
    """

    status: Literal["learned", "many_faces", "no_clear_face", "no_camera"]
    photos_used: int = 0


class VisualRecord(BaseModel):
    """Una observación guardada.

    Attributes:
        id: Identificador.
        created_at: Momento de la foto, en segundos.
        observation: Lo que se vio.
    """

    id: int
    created_at: float
    observation: VisualObservation


class VisualTrend(BaseModel):
    """Una costumbre calculada a partir de las observaciones.

    Attributes:
        field: Campo de la observación.
        value: Valor de costumbre.
        count: Fotos en que aparece.
        total: Fotos en que ese campo se pudo ver.
        recent_value: Valor distinto en las últimas fotos, si cambió.
    """

    field: str
    value: str
    count: int
    total: int
    recent_value: str | None = None


class PhotoResult(BaseModel):
    """Resultado de intentar tomar una foto para Nova.

    Attributes:
        status: Si se obtuvo la foto o por qué no.
        data_url: La imagen como data URL, si se obtuvo.
    """

    status: PhotoStatus
    data_url: str | None = None


class PhotoUsage(BaseModel):
    """Fotos tomadas en un día; se guarda en disco para que reiniciar no borre el límite.

    Attributes:
        day: Fecha en formato ISO.
        count: Fotos tomadas ese día.
    """

    day: str
    count: int = 0


class GlanceDecision(BaseModel):
    """Lo que Nova concluye de un vistazo que dio por su cuenta.

    Attributes:
        observation: Una frase objetiva de lo que vio que importa para entender a Carlos.
        speak: Si vale la pena interrumpir para decirle algo.
        say: Lo que diría, una frase corta; vacío si no habla.
    """

    # La API de salidas estructuradas exige que el esquema no admita campos extra.
    model_config = ConfigDict(extra="forbid")

    observation: str
    speak: bool
    say: str


class SurroundingsNote(BaseModel):
    """Algo que Nova notó del entorno de Carlos sin que se lo pidiera.

    Attributes:
        at: Momento en segundos.
        kind: Qué la hizo mirar.
        reason: El motivo en palabras, para el modelo.
        observation: Lo que vio.
    """

    at: float
    kind: GlanceKind
    reason: str
    observation: str
