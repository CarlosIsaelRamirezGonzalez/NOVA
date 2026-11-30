"""Las emociones de Nova y lo que se separa del texto de Claude mientras llega."""
from pydantic import BaseModel, Field

from services.schemas.common import Emotion, MovePlace


class EmotionComponent(BaseModel):
    """Una emoción dentro de una mezcla.

    Attributes:
        name: Emoción sentida.
        intensity: Fuerza de la emoción, de 0 a 1.
    """

    name: Emotion
    intensity: float = Field(ge=0, le=1)


class EmotionBlend(BaseModel):
    """Mezcla de emociones sentidas al mismo tiempo.

    Attributes:
        components: Emociones presentes; vacía significa calma.
    """

    components: list[EmotionComponent] = Field(default_factory=list)


class FilteredText(BaseModel):
    """Resultado de separar las etiquetas del texto.

    Attributes:
        text: Texto limpio que se puede mostrar y pronunciar.
        blends: Mezclas encontradas, en orden de aparición.
        photo_requested: Si Nova pidió ver la cámara.
        forget_requested: Si Nova decidió olvidar algo porque se lo pedí.
        search_query: Lo que Nova quiere buscar en internet, si pidió hacerlo.
        write_instructions: Lo que Nova debe escribir en la app al frente, si pidió hacerlo.
        move_place: A dónde quiere moverse Nova en la pantalla, si pidió hacerlo.
        learn_face_requested: Si Nova debe aprender mi cara porque se lo pedí.
        email_request: Lo que debe llevar el reporte por correo, si pidió mandarlo.
        browse_task: Lo que Nova debe hacer en mi navegador, si pidió usarlo.
    """

    text: str = ""
    blends: list[EmotionBlend] = Field(default_factory=list)
    photo_requested: bool = False
    forget_requested: bool = False
    search_query: str | None = None
    write_instructions: str | None = None
    move_place: MovePlace | None = None
    learn_face_requested: bool = False
    email_request: str | None = None
    browse_task: str | None = None
