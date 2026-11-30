"""Lo que Nova hace en la Mac: escribir en la app al frente y presentar en Keynote."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

from services.schemas.common import WriteStatus


class SlideBrief(BaseModel):
    """Lo que Nova debe contar en una diapositiva de su presentación.

    Attributes:
        title: Título de la diapositiva.
        points: Hechos que puede usar al hablar de ella.
    """

    title: str
    points: str


class FrontApp(BaseModel):
    """App que tengo al frente.

    Attributes:
        pid: Proceso de la app.
        bundle_id: Identificador de la app en macOS.
        name: Nombre visible.
    """

    pid: int
    bundle_id: str
    name: str


class WritingDraft(BaseModel):
    """Texto que el redactor propone teclear.

    Attributes:
        existing_draft: Lo que ya estaba escrito en el campo.
        text: Texto para escribir en el cursor.
        problem: `no_field` si no se ve dónde escribir.
    """

    # Así lo exige la salida en JSON de la API: ningún campo de más.
    model_config = ConfigDict(extra="forbid")

    existing_draft: str
    text: str
    problem: Literal["none", "no_field"]


class WriteResult(BaseModel):
    """Cómo terminó un intento de escribir en la app al frente.

    Attributes:
        status: Resultado.
        app_name: App en la que se intentó, si se llegó a saber.
    """

    status: WriteStatus
    app_name: str = "esa app"
