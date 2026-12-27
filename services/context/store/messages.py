"""La conversación guardada: agregar, leer y borrar mensajes."""

from services.context.store.database import Database, serialized
from services.schemas import MessageRole, StoredMessage


class MessagesTable(Database):
    """Los mensajes de la conversación."""

    @serialized
    def add_message(self, role: MessageRole, content: str) -> None:
        """Guarda un mensaje de la conversación.

        Args:
            role: Quién lo escribió.
            content: Texto del mensaje. Ejemplo: `"¿Qué tal estuvo tu día?"`.
        """
        with self.connection:
            self.connection.execute(
                "INSERT INTO messages (role, content, created_at) VALUES (?, ?, ?)",
                (role, content, self.clock()),
            )

    @serialized
    def last_message_id(self) -> int | None:
        """Busca el mensaje más reciente.

        Returns:
            Su identificador, o `None` si no hay mensajes. Ejemplo: `1842`.
        """
        return self.connection.execute("SELECT MAX(id) FROM messages").fetchone()[0]

    @serialized
    def delete_last_message(self) -> None:
        """Borra el último mensaje, por ejemplo el de un turno que falló."""
        with self.connection:
            self.connection.execute("DELETE FROM messages WHERE id = (SELECT MAX(id) FROM messages)")

    @serialized
    def recent_messages(self, limit: int) -> list[StoredMessage]:
        """Lee los mensajes más recientes.

        Args:
            limit: Cuántos mensajes leer como máximo. Ejemplo: `40`.

        Returns:
            Los mensajes, del más antiguo al más reciente.
        """
        rows = self.connection.execute(
            "SELECT role, content, created_at FROM messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            StoredMessage(role=role, content=content, created_at=created_at)
            for role, content, created_at in reversed(rows)
        ]

    @serialized
    def last_user_message_at(self) -> float | None:
        """Busca cuándo escribí por última vez.

        Returns:
            El momento en segundos, o `None` si nunca ha escrito. Ejemplo: `1798380000.52`
            (segundos desde 1970, como `time.time()`).
        """
        row = self.connection.execute(
            "SELECT created_at FROM messages WHERE role = 'user' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return row[0] if row else None

    @serialized
    def delete_messages_containing(self, term: str) -> int:
        """Borra de la conversación los mensajes que mencionan un término.

        Args:
            term: Palabra específica que hay que eliminar. Ejemplo: `"Mariana"`.

        Returns:
            Cuántos mensajes se borraron. Ejemplo: `3`.
        """
        pattern = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        with self.connection:
            # Primero anota cuáles son: al sobrescribirlos ya no contendrían el término.
            rows = self.connection.execute(
                "SELECT id FROM messages WHERE content LIKE ? ESCAPE '\\'", [pattern]
            ).fetchall()
            for (message_id,) in rows:
                self._overwrite("messages", "id = ?", [message_id])
                self.connection.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        return len(rows)

    def _delete_exchange(self, message_id: int) -> None:
        """Borra un mensaje y la respuesta que le siguió.

        Args:
            message_id: Mensaje de donde salió un recuerdo. Ejemplo: `1837`.
        """
        next_row = self.connection.execute(
            "SELECT id, role FROM messages WHERE id > ? ORDER BY id LIMIT 1", (message_id,)
        ).fetchone()
        self._overwrite("messages", "id = ?", [message_id])
        self.connection.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        if next_row and next_row[1] == "assistant":
            self._overwrite("messages", "id = ?", [next_row[0]])
            self.connection.execute("DELETE FROM messages WHERE id = ?", (next_row[0],))
