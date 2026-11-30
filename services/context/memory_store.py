"""Memoria persistente de Nova en SQLite: conversación, ánimo, recuerdos, lo visual y los gastos.

Es la fuente de la verdad; se guarda en un archivo local que no entra a git. Cada tabla vive en
`services/context/store/`, y `MemoryStore` las junta sobre la misma conexión y el mismo candado.
"""

from services.context.store.memories import MemoriesTable
from services.context.store.mood import MoodTable
from services.context.store.usage import UsageTable
from services.context.store.visual import VisualTable


class MemoryStore(MemoriesTable, MoodTable, VisualTable, UsageTable):
    """Guarda y recupera lo que debe sobrevivir a un reinicio."""
