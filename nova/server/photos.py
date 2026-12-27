"""Pedir una foto a la interfaz, respetando los límites de uso que decide el código, no el modelo."""

from nova.server.replies import PendingReplies
from nova.server.screens import ClientSocket, send
from services.context.photo_budget_service import PhotoBudgetService
from services.schemas import PhotoRequestEvent, PhotoResponse, PhotoResult

# Alcanza para contestar el permiso de la cámara la primera vez.
PHOTO_TIMEOUT_SECONDS = 30
# Las fotos que pido a propósito no deben quedarse sin cupo por los vistazos de rutina.
DAILY_PHOTO_LIMIT = 60


class PhotoTaker:
    """Pide fotos a la pantalla y lleva la cuenta de cuántas quedan."""

    def __init__(self, budget: PhotoBudgetService) -> None:
        """Prepara las peticiones.

        Args:
            budget: Límite diario y espera entre fotos.
        """
        self.budget = budget
        self.replies: PendingReplies[str | None] = PendingReplies()

    async def take(
        self, socket: ClientSocket, ignore_cooldown: bool = False, ambient: bool = False
    ) -> PhotoResult:
        """Intenta obtener una foto de la pantalla.

        Args:
            socket: Pantalla que tiene la cámara.
            ignore_cooldown: Si no hace falta la espera entre fotos. Ejemplo: `False`.
            ambient: Si Nova mira por su cuenta; la interfaz no la pone en el chat. Ejemplo:
                `True` en un vistazo.

        Returns:
            La foto, o el motivo por el que no se obtuvo.
        """
        # Los límites se comprueban aquí, sin importar lo que haya pedido el modelo.
        status = self.budget.check(ignore_cooldown)
        if status != "granted":
            print(f"[Photo] denied: {status}", flush=True)
            return PhotoResult(status=status)

        request_id = self.replies.new_id()
        event = PhotoRequestEvent(request_id=request_id, remaining=self.budget.remaining(), ambient=ambient)
        try:
            data_url = await self.replies.ask(request_id, lambda: send(socket, event), PHOTO_TIMEOUT_SECONDS)
        except TimeoutError:
            print("[Photo] browser did not respond", flush=True)
            return PhotoResult(status="failed")

        # Sin imagen significa que la cámara no se pudo encender; eso no gasta cupo.
        if data_url is None:
            print("[Photo] camera unavailable", flush=True)
            return PhotoResult(status="camera_off")

        self.budget.record()
        print(f"[Photo] taken, {self.budget.remaining()} left today", flush=True)
        return PhotoResult(status="granted", data_url=data_url)

    def resolve(self, response: PhotoResponse) -> None:
        """Entrega al turno en espera la foto que envió la pantalla.

        Args:
            response: Respuesta de la pantalla; se ignora si no es la que se esperaba.
        """
        self.replies.resolve(response.request_id, response.data_url)
