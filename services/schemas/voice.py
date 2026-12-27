"""La voz: lo que se le pide a ElevenLabs, la huella de mi voz y los ruidos del cuarto."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ElevenLabsHeaders(BaseModel):
    """Cabeceras HTTP que requiere la API de ElevenLabs.

    Attributes:
        xi_api_key: Clave secreta.
        content_type: Valor de la cabecera `Content-Type`.
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    xi_api_key: str = Field(alias="xi-api-key", repr=False)
    content_type: str = Field(default="application/json", alias="Content-Type")


class VoiceSettings(BaseModel):
    """Cómo suena la voz de Nova.

    Attributes:
        stability: Menos estabilidad da más rango emocional.
        similarity_boost: Qué tanto se apega a la voz original.
        style: Qué tanto exagera el estilo de la voz.
        speed: Multiplicador de la velocidad de habla.
    """

    # Estable y con poco estilo: suena más pareja y menos sensual.
    stability: float = 0.6
    similarity_boost: float = 0.75
    style: float = 0.1
    speed: float = 1.05


class TtsRequest(BaseModel):
    """Cuerpo de una petición a la API de voz.

    Attributes:
        text: Texto que se va a pronunciar.
        model_id: Modelo de voz.
        voice_settings: Cómo suena la voz.
    """

    text: str
    model_id: str
    voice_settings: VoiceSettings


class VoiceCheck(BaseModel):
    """Resultado de comparar una petición dicha en voz alta con mi voz.

    Attributes:
        carlos_speaking: Si la voz se parece lo suficiente a la mía.
        similarity: Parecido, de -1 a 1; se registra para poder ajustar el umbral.
    """

    carlos_speaking: bool
    similarity: float


class VoiceEnrollment(BaseModel):
    """Resultado de aprender mi voz.

    Attributes:
        status: Si la aprendió o por qué no.
        seconds_used: Segundos de voz que sirvieron.
    """

    status: Literal["learned", "too_short", "unavailable"]
    seconds_used: float = 0.0


class VoiceQuota(BaseModel):
    """Créditos de voz según ElevenLabs.

    Attributes:
        tier: Plan contratado.
        used: Créditos usados en el periodo.
        limit: Créditos incluidos en el periodo.
        resets_at: Cuándo se renuevan, en segundos; `None` si no se conoce.
    """

    tier: str
    used: int
    limit: int
    resets_at: int | None = None


class SoundEvent(BaseModel):
    """Un sonido del cuarto que vale la pena revisar.

    Attributes:
        label: Nombre del sonido en AudioSet, en inglés.
        probability: Qué tan seguro está el modelo, de 0 a 1.
    """

    label: str
    probability: float


class VoskWord(BaseModel):
    """Una palabra que reconoció Vosk.

    Attributes:
        word: La palabra.
        conf: Qué tan seguro está, de 0 a 1.
        start: Segundo en que empieza.
        end: Segundo en que termina.
    """

    word: str
    conf: float
    start: float
    end: float


class VoskResult(BaseModel):
    """Lo que reconoció Vosk en un tramo de audio.

    Attributes:
        result: Las palabras, con su confianza y sus tiempos; vacía si no reconoció ninguna.
    """

    result: list[VoskWord] = []


class ElevenLabsSubscription(BaseModel):
    """Lo que responde ElevenLabs sobre el plan de voz; se ignora lo que Nova no usa.

    Attributes:
        tier: Plan contratado.
        character_count: Créditos usados en el periodo.
        character_limit: Créditos incluidos en el periodo.
        next_character_count_reset_unix: Cuándo se renuevan, en segundos; `None` si no lo dice.
    """

    tier: str
    character_count: int
    character_limit: int
    next_character_count_reset_unix: int | None = None
