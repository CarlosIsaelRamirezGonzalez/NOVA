"""La memoria: mensajes y ánimo guardados, recuerdos, búsqueda por significado y la nube."""
from pydantic import BaseModel, ConfigDict, Field

from services.schemas.common import MemoryKind, MessageRole
from services.schemas.emotions import EmotionBlend


class ForgetDecision(BaseModel):
    """Lo que decide el modelo que resuelve qué quiero olvidar.

    Attributes:
        memory_ids: Recuerdos que hay que borrar.
        search_terms: Palabras muy específicas, como nombres, para borrar los mensajes que las
            mencionan.
    """

    model_config = ConfigDict(extra="forbid")

    memory_ids: list[int]
    search_terms: list[str]


class StoredMessage(BaseModel):
    """Un mensaje leído de la memoria persistente.

    Attributes:
        role: Quién lo escribió.
        content: Texto del mensaje.
        created_at: Momento en que se guardó, en segundos.
    """

    role: MessageRole
    content: str
    created_at: float


class StoredMood(BaseModel):
    """Estado emocional leído de la memoria persistente.

    Attributes:
        blend: Emociones que sentía Nova.
        updated_at: Momento en que se guardó, en segundos.
    """

    blend: EmotionBlend
    updated_at: float


class ExtractedMemory(BaseModel):
    """Un recuerdo propuesto por el modelo extractor.

    Attributes:
        content: El recuerdo, en una frase en español.
        kind: Tipo de recuerdo.
        importance: Qué tanto importa, de 0 a 1.
        replaces: Identificador del recuerdo que corrige o actualiza, si alguno.
    """

    model_config = ConfigDict(extra="forbid")

    content: str
    kind: MemoryKind
    importance: float
    replaces: int | None


class ExtractionResult(BaseModel):
    """Respuesta del modelo extractor.

    Attributes:
        memories: Recuerdos nuevos; vacía si no hay nada que valga la pena guardar.
    """

    model_config = ConfigDict(extra="forbid")

    memories: list[ExtractedMemory]


class Memory(BaseModel):
    """Un recuerdo guardado.

    Attributes:
        id: Identificador en la base de datos.
        kind: Tipo de recuerdo.
        content: El recuerdo, en una frase en español.
        importance: Qué tanto importa, de 0 a 1.
        emotions: Lo que sentía Nova cuando se formó.
        source_message_id: Mensaje de donde salió.
        created_at: Momento en que se guardó, en segundos.
    """

    id: int
    kind: MemoryKind
    content: str
    importance: float
    emotions: EmotionBlend
    source_message_id: int | None
    created_at: float

    @property
    def intensity(self) -> float:
        """Calcula qué tan intensa fue la emoción de este recuerdo.

        Returns:
            La intensidad de la emoción más fuerte, o 0 si Nova estaba en calma.
            Ejemplo: `0.8`.
        """
        return max((item.intensity for item in self.emotions.components), default=0.0)


class VectorHit(BaseModel):
    """Un resultado de la búsqueda por significado.

    Attributes:
        memory_id: Identificador del recuerdo encontrado.
        score: Parecido con lo que se buscó, de 0 a 1 aproximadamente.
    """

    memory_id: int
    score: float


class SyncSettings(BaseModel):
    """Datos de conexión de la base en la nube.

    Attributes:
        database_url: Dirección de la base en Turso.
        auth_token: Clave secreta de esa base.
    """

    model_config = ConfigDict(frozen=True)

    database_url: str
    auth_token: str = Field(repr=False)
