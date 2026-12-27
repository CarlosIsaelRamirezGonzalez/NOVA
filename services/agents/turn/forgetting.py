"""Olvidar de verdad: cuando pido que olvide algo, se borra de todos lados, no solo de la plática."""

from typing import TYPE_CHECKING

from services.agents.turn.intents import FACE_FORGET, VISUAL_FORGET, VOICE_FORGET
from services.context.memory_service import MemoryService
from services.context.memory_store import MemoryStore
from services.context.visual_memory_service import VisualMemoryService

# Las huellas de cara y voz solo existen en la Mac: sus librerías no se cargan en la web.
if TYPE_CHECKING:
    from services.context.face_identity_service import FaceIdentityService
    from services.context.voice_identity_service import VoiceIdentityService


class Forgetter:
    """Borra lo que pedí olvidar: recuerdos, lo que notó de cómo me veo, y las huellas que nombre."""

    def __init__(
        self,
        memory: MemoryService,
        store: MemoryStore | None,
        visual: VisualMemoryService | None,
        faces: "FaceIdentityService | None",
        voices: "VoiceIdentityService | None",
    ) -> None:
        """Prepara el borrado.

        Args:
            memory: Recuerdos de largo plazo.
            store: Base con las observaciones visuales.
            visual: Lo que ha notado de cómo me veo, si existe.
            faces: Huella de mi cara, si existe.
            voices: Huella de mi voz, si existe.
        """
        self.memory = memory
        self.store = store
        self.visual = visual
        self.faces = faces
        self.voices = voices

    async def forget(self, request: str) -> int:
        """Borra lo que corresponde a lo que pedí.

        Args:
            request: Mi mensaje pidiendo olvidar algo. Ejemplo: `"Olvida lo de mi cara"`.

        Returns:
            Cuántas cosas se borraron. Ejemplo: `1`.

        """
        forgotten = await self.memory.forget_from_request(request)
        erased = len(forgotten)
        if self.visual and VISUAL_FORGET.search(request):
            erased += self.store.delete_visual_observations()
        # Mi cara no se borra con otra frase: solo si la menciono.
        if self.faces and FACE_FORGET.search(request) and self.faces.forget():
            erased += 1
        # Lo mismo con mi voz.
        if self.voices and VOICE_FORGET.search(request) and self.voices.forget():
            erased += 1
        return erased
