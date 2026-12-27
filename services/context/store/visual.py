"""Lo que Nova ha notado de cómo me veo: solo campos fijos, nunca la foto."""

from services.context.store.database import Database, serialized
from services.schemas import VisualObservation, VisualRecord


class VisualTable(Database):
    """Las observaciones visuales."""

    @serialized
    def add_visual_observation(self, observation: VisualObservation) -> None:
        """Guarda lo que se vio en una foto; la foto en sí nunca llega aquí.

        Args:
            observation: Campos permitidos de la foto.
        """
        with self.connection:
            self.connection.execute(
                "INSERT INTO visual_observations (content, created_at) VALUES (?, ?)",
                (observation.model_dump_json(), self.clock()),
            )

    @serialized
    def visual_observations(self) -> list[VisualRecord]:
        """Lee las observaciones visuales.

        Returns:
            Las observaciones, de la más antigua a la más nueva.
        """
        rows = self.connection.execute(
            "SELECT id, content, created_at FROM visual_observations ORDER BY created_at, id"
        ).fetchall()
        return [
            VisualRecord(
                id=row[0],
                created_at=row[2],
                observation=VisualObservation.model_validate_json(row[1]),
            )
            for row in rows
        ]

    @serialized
    def delete_visual_observations(self, observation_id: int | None = None) -> int:
        """Borra observaciones visuales para siempre.

        Args:
            observation_id: Observación que se va a borrar; sin ella, se borran todas.
                Ejemplo: `7`.

        Returns:
            Cuántas se borraron. Ejemplo: `1`.
        """
        where = "id = ?" if observation_id is not None else "1 = 1"
        parameters: list[object] = [observation_id] if observation_id is not None else []
        count = self.connection.execute(
            f"SELECT COUNT(*) FROM visual_observations WHERE {where}", parameters
        ).fetchone()[0]
        with self.connection:
            self._overwrite("visual_observations", where, parameters)
            self.connection.execute(f"DELETE FROM visual_observations WHERE {where}", parameters)
        return count
