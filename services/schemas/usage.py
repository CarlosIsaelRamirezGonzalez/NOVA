"""Lo que cuesta cada llamada a las APIs y los resúmenes de la vista de gastos."""
from pydantic import BaseModel

from services.schemas.common import UsagePurpose


class UsageRecord(BaseModel):
    """Una llamada a una API, como se guarda en la memoria.

    Attributes:
        purpose: Para qué fue.
        input_tokens: Tokens de entrada, con y sin caché.
        output_tokens: Tokens de salida.
        searches: Búsquedas web.
        credits: Créditos de voz.
        cost_usd: Costo estimado en dólares; no incluye planes fijos.
    """

    purpose: UsagePurpose
    input_tokens: int = 0
    output_tokens: int = 0
    searches: int = 0
    credits: int = 0
    cost_usd: float = 0.0


class UsageDayRow(UsageRecord):
    """Gasto acumulado de un servicio en un día.

    Attributes:
        day: Fecha local en formato `YYYY-MM-DD`.
        calls: Número de llamadas.
    """

    day: str
    calls: int


class UsageDay(BaseModel):
    """Gasto de un día, para la gráfica.

    Attributes:
        day: Fecha local en formato `YYYY-MM-DD`.
        conversation: Dólares en conversación.
        memory: Dólares en recuerdos.
        search: Dólares en búsquedas.
        report: Dólares en reportes por correo.
        browser: Dólares en tareas en el navegador.
        writing: Dólares en escribir en la app al frente.
        glance: Dólares en vistazos que Nova da por su cuenta.
    """

    day: str
    conversation: float
    memory: float
    search: float
    report: float = 0.0
    browser: float = 0.0
    writing: float = 0.0
    glance: float = 0.0


class UsageServiceTotal(UsageRecord):
    """Gasto del mes de un servicio.

    Attributes:
        calls: Número de llamadas.
    """

    calls: int
