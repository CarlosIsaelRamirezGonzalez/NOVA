"""El ánimo de Nova, guardado para que sobreviva a un reinicio."""

from pydantic import ValidationError

from services.context.store.database import Database, serialized
from services.schemas import EmotionBlend, StoredMood


class MoodTable(Database):
    """El último estado emocional de Nova."""

    @serialized
    def save_mood(self, blend: EmotionBlend) -> None:
        """Guarda el estado emocional actual.

        Args:
            blend: Emociones que siente Nova ahora.
        """
        with self.connection:
            self.connection.execute(
                "INSERT INTO mood (id, blend, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET blend = excluded.blend, "
                "updated_at = excluded.updated_at",
                (blend.model_dump_json(), self.clock()),
            )

    @serialized
    def load_mood(self) -> StoredMood | None:
        """Lee el último estado emocional guardado.

        Returns:
            El estado y cuándo se guardó, o `None` si no hay o está dañado.
        """
        row = self.connection.execute("SELECT blend, updated_at FROM mood").fetchone()
        if row is None:
            return None
        try:
            return StoredMood(blend=EmotionBlend.model_validate_json(row[0]), updated_at=row[1])
        except ValidationError:
            return None
