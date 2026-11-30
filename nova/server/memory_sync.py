"""Subir la memoria a la nube: cada cierto tiempo en la Mac, y al terminar cada turno en la web."""

import asyncio

from services.agents.report_service import ReportService
from services.context.memory_service import MemoryService
from services.context.memory_store import MemoryStore

# Sincronizar cuesta casi un segundo de red, así que se agrupan los cambios.
SYNC_SECONDS = 30


class MemorySync:
    """Decide cuándo se sube la memoria, siempre en otro hilo para no trabar a Nova."""

    def __init__(self, store: MemoryStore, memory: MemoryService, reports: ReportService | None) -> None:
        """Prepara la sincronización sin empezarla.

        Args:
            store: Memoria que se sube.
            memory: Forma los recuerdos de cada turno; se espera a que termine antes de subir.
            reports: Reportes por correo en curso, si están configurados.
        """
        self.store = store
        self.memory = memory
        self.reports = reports
        self.periodic: asyncio.Task[None] | None = None
        self.pending: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        """Sube los cambios cada cierto tiempo, mientras el servidor esté en marcha."""
        self.periodic = asyncio.create_task(self._keep_synced())

    async def stop(self) -> None:
        """Deja de subir cada cierto tiempo."""
        if self.periodic:
            self.periodic.cancel()
            await asyncio.gather(self.periodic, return_exceptions=True)

    def soon(self) -> None:
        """Sube la memoria en cuanto terminen los recuerdos de este turno, sin trabar el siguiente."""

        async def sync() -> None:
            """Espera las extracciones en curso y sube los cambios."""
            if self.memory.pending:
                await asyncio.gather(*self.memory.pending, return_exceptions=True)
            await asyncio.to_thread(self.store.sync)

        task = asyncio.create_task(sync())
        self.pending.add(task)
        task.add_done_callback(self.pending.discard)

    async def flush(self) -> None:
        """Espera a que se formen los recuerdos y los reportes pendientes, y sube todo a la nube.

        La web lo llama al cerrarse cada conexión: después, la instancia puede congelarse.
        """
        if self.reports and self.reports.pending:
            await asyncio.gather(*self.reports.pending, return_exceptions=True)
        if self.memory.pending:
            await asyncio.gather(*self.memory.pending, return_exceptions=True)
        if self.pending:
            await asyncio.gather(*self.pending, return_exceptions=True)
        await asyncio.to_thread(self.store.sync)

    async def _keep_synced(self) -> None:
        """Sube los cambios a la nube cada cierto tiempo, en otro hilo para no trabar a Nova."""
        while True:
            await asyncio.sleep(SYNC_SECONDS)
            await asyncio.to_thread(self.store.sync)
