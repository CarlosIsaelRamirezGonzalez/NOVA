"""Los recuerdos de largo plazo: guardarlos, leerlos y borrarlos de verdad junto con su origen."""

from services.context.store.database import Database, serialized
from services.context.store.messages import MessagesTable
from services.schemas import EmotionBlend, Memory, MemoryKind

MEMORY_COLUMNS = "id, kind, content, importance, emotions, source_message_id, created_at"


class MemoriesTable(MessagesTable, Database):
    """Los recuerdos; al borrar uno se borra también la plática de donde salió."""

    @serialized
    def add_memory(
        self,
        kind: MemoryKind,
        content: str,
        importance: float,
        emotions: EmotionBlend,
        source_message_id: int | None,
        replaces: int | None = None,
    ) -> Memory:
        """Guarda un recuerdo nuevo. Si corrige otro, el anterior se conserva como obsoleto.

        Args:
            kind: Tipo de recuerdo.
            content: El recuerdo, en una frase. Ejemplo: `"Carlos no soporta el cilantro"`.
            importance: Qué tanto importa, de 0 a 1. Ejemplo: `0.7`.
            emotions: Lo que sentía Nova en ese momento.
            source_message_id: Mensaje de donde salió. Ejemplo: `1837`.
            replaces: Identificador del recuerdo que queda obsoleto, si alguno. Ejemplo: `52`.

        Returns:
            El recuerdo guardado.
        """
        now = self.clock()
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO memories (kind, content, importance, emotions, source_message_id, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (kind, content, importance, emotions.model_dump_json(), source_message_id, now),
            )
            memory_id = cursor.lastrowid
            if replaces is not None:
                self.connection.execute(
                    "UPDATE memories SET superseded_by = ? WHERE id = ? AND superseded_by IS NULL",
                    (memory_id, replaces),
                )
        return Memory(
            id=memory_id,
            kind=kind,
            content=content,
            importance=importance,
            emotions=emotions,
            source_message_id=source_message_id,
            created_at=now,
        )

    @serialized
    def delete_memories(self, memory_ids: list[int]) -> list[Memory]:
        """Borra recuerdos para siempre, junto con sus versiones obsoletas y su origen.

        Args:
            memory_ids: Recuerdos que se van a borrar. Ejemplo: `[52, 61]`.

        Returns:
            Los recuerdos vigentes que se borraron.
        """
        memories = self.memories_by_id(memory_ids)
        if not memories:
            return []

        ids = [memory.id for memory in memories]
        marks = ", ".join("?" for _ in ids)
        with self.connection:
            # Incluye las versiones anteriores: "trabaja en Atom" no debe sobrevivir a su corrección.
            sources = self.connection.execute(
                f"SELECT source_message_id FROM memories WHERE id IN ({marks}) "
                f"OR superseded_by IN ({marks})",
                [*ids, *ids],
            ).fetchall()
            where = f"id IN ({marks}) OR superseded_by IN ({marks})"
            self._overwrite("memories", where, [*ids, *ids])
            self.connection.execute(f"DELETE FROM memories WHERE {where}", [*ids, *ids])
            for (source_id,) in sources:
                if source_id is not None:
                    self._delete_exchange(source_id)
        return memories

    @serialized
    def active_memories(self) -> list[Memory]:
        """Lee todos los recuerdos vigentes.

        Returns:
            Los recuerdos que no han sido reemplazados.
        """
        rows = self.connection.execute(
            f"SELECT {MEMORY_COLUMNS} FROM memories WHERE superseded_by IS NULL ORDER BY id"
        ).fetchall()
        return [self._to_memory(row) for row in rows]

    @serialized
    def memories_by_id(self, memory_ids: list[int]) -> list[Memory]:
        """Lee recuerdos vigentes por su identificador.

        Args:
            memory_ids: Identificadores buscados. Ejemplo: `[52, 61, 70]`.

        Returns:
            Los recuerdos encontrados; omite los que ya fueron reemplazados.
        """
        if not memory_ids:
            return []
        marks = ", ".join("?" for _ in memory_ids)
        rows = self.connection.execute(
            f"SELECT {MEMORY_COLUMNS} FROM memories "
            f"WHERE superseded_by IS NULL AND id IN ({marks})",
            memory_ids,
        ).fetchall()
        return [self._to_memory(row) for row in rows]

    @serialized
    def profile_memories(self, minimum: float, limit: int) -> list[Memory]:
        """Lee el perfil: lo que Nova debe tener siempre presente, venga o no al caso.

        Incluye sus gustos y las personas de su vida, porque buscar por significado no los
        encuentra: una cena no se parece en nada a "no soporta el cilantro".

        Args:
            minimum: Importancia mínima de los demás recuerdos para entrar al perfil. Ejemplo:
                `0.8`.
            limit: Cuántos leer como máximo. Ejemplo: `25`.

        Returns:
            Los recuerdos, del más importante al menos importante.
        """
        rows = self.connection.execute(
            f"SELECT {MEMORY_COLUMNS} FROM memories WHERE superseded_by IS NULL "
            "AND (importance >= ? OR kind IN ('preference', 'person')) "
            "ORDER BY importance DESC, id DESC LIMIT ?",
            (minimum, limit),
        ).fetchall()
        return [self._to_memory(row) for row in rows]

    @staticmethod
    def _to_memory(row: tuple[int, MemoryKind, str, float, str, int | None, float]) -> Memory:
        """Convierte una fila de la base de datos en un recuerdo.

        Args:
            row: Fila con las columnas de `MEMORY_COLUMNS`. Ejemplo:
                `(52, "preference", "Carlos no soporta el cilantro", 0.7,
                '{"components": [{"name": "happy", "intensity": 0.6}]}', 1837, 1798380000.52)`.

        Returns:
            El recuerdo.
        """
        memory_id, kind, content, importance, emotions, source_message_id, created_at = row
        return Memory(
            id=memory_id,
            kind=kind,
            content=content,
            importance=importance,
            emotions=EmotionBlend.model_validate_json(emotions),
            source_message_id=source_message_id,
            created_at=created_at,
        )
