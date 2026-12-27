"""La base de datos de Nova: la conexión, el candado, la sincronización con la nube y el borrado seguro."""

import functools
import os
import sqlite3
import threading
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Concatenate, ParamSpec, TypeVar

import certifi
import turso.sync

from services.schemas import SyncSettings

SCHEMA_VERSION = 3
OWNER_ONLY = 0o600

# Sin llaves foráneas a propósito: SQLite no las aplicaba aquí, pero la nube sí, y al repetir los
# cambios en otro orden rechazaba recuerdos válidos y detenía toda la sincronización.
SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS mood (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    blend TEXT NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    importance REAL NOT NULL,
    emotions TEXT NOT NULL,
    source_message_id INTEGER,
    created_at REAL NOT NULL,
    superseded_by INTEGER
);
CREATE TABLE IF NOT EXISTS visual_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purpose TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    searches INTEGER NOT NULL,
    credits INTEGER NOT NULL,
    cost_usd REAL NOT NULL,
    created_at REAL NOT NULL
);
"""

Params = ParamSpec("Params")
Result = TypeVar("Result")


def serialized(
    method: Callable[Concatenate["Database", Params], Result],
) -> Callable[Concatenate["Database", Params], Result]:
    """Hace que un método espere si la base se está sincronizando en otro hilo.

    Args:
        method: Método que usa la conexión.

    Returns:
        El mismo método, protegido con el candado de la base.
    """

    @functools.wraps(method)
    def locked(self: "Database", *args: Params.args, **kwargs: Params.kwargs) -> Result:
        """Ejecuta el método con el candado tomado.

        Args:
            self: Memoria persistente.
            *args: Argumentos del método.
            **kwargs: Argumentos con nombre del método.

        Returns:
            Lo que devuelva el método.
        """
        with self.lock:
            return method(self, *args, **kwargs)

    return locked


class Database:
    """La conexión con la base, compartida por las tablas de la memoria."""

    def __init__(
        self,
        path: Path,
        clock: Callable[[], float] = time.time,
        sync: SyncSettings | None = None,
    ) -> None:
        """Abre la base de datos y la crea si no existe.

        Args:
            path: Archivo de la base de datos. Ejemplo: `Path(".../Nova/data/nova_synced.db")`.
            clock: Reloj en segundos reales; se puede sustituir en las pruebas.
            sync: Base en la nube que se mantiene al día; sin ella, todo se queda en este equipo.
        """
        self.clock = clock
        self.lock = threading.RLock()
        self.traces_pending = False
        self.path = path
        self.sync_settings = sync
        self.is_synced = sync is not None
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = self._open(path, sync)

        # Al borrar, sobrescribe los bytes: un recuerdo olvidado no queda oculto en el archivo.
        self.connection.execute("PRAGMA secure_delete = ON")

        # Crea las tablas y deja el archivo legible solo para tu usuario.
        with self.connection:
            self.connection.executescript(SCHEMA)
            self.connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._restrict_files()

    @staticmethod
    def _open(path: Path, sync: SyncSettings | None) -> object:
        """Abre la conexión, local o sincronizada con la nube.

        Args:
            path: Archivo de la base de datos. Ejemplo: `Path(".../Nova/data/nova_synced.db")`.
            sync: Base en la nube, si hay.

        Returns:
            Una conexión con la interfaz de `sqlite3`.
        """
        if sync is None:
            return sqlite3.connect(path)

        # La librería usa los certificados del sistema, y el Python de macOS no trae ninguno.
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
        return turso.sync.connect(str(path), sync.database_url, auth_token=sync.auth_token)

    def _restrict_files(self) -> None:
        """Deja la base y sus archivos auxiliares legibles solo para tu usuario."""
        for file in self.path.parent.glob(f"{self.path.name}*"):
            file.chmod(OWNER_ONLY)

    def sync(self, erase_local_traces: bool = False) -> None:
        """Sube los cambios pendientes a la nube. Sin red, quedan guardados para el siguiente intento.

        Args:
            erase_local_traces: Rehace la copia local; se usa después de olvidar algo, porque el
                registro de cambios de la sincronización guarda el texto aunque se borre la fila.
                Ejemplo: `True`.
        """
        if not self.is_synced:
            return
        with self.lock:
            self.traces_pending = self.traces_pending or erase_local_traces
            try:
                if self.connection.stats().cdc_operations > 0:
                    self.connection.push()
                if self.traces_pending:
                    self._rebuild_local_copy()
                self._restrict_files()
            except Exception:
                # Sin confirmar la subida no se borra nada: se reintenta en la siguiente vuelta.
                traceback.print_exc()

    def pull(self) -> bool:
        """Baja de la nube lo que otra copia haya guardado desde la última vez.

        La versión web puede despertar en una instancia que lleva rato abierta: sin esto,
        contestaría con una conversación vieja.

        Returns:
            Si llegó algo nuevo. Sin nube o sin red, `False`. Ejemplo: `True`.
        """
        if not self.is_synced:
            return False
        with self.lock:
            try:
                return bool(self.connection.pull())
            except Exception:
                traceback.print_exc()
                return False

    def _rebuild_local_copy(self) -> None:
        """Borra la copia local y la vuelve a bajar de la nube, ya sin lo olvidado.

        Solo se llama después de una subida exitosa, así que no se pierde nada.
        """
        self.connection.close()
        for file in self.path.parent.glob(f"{self.path.name}*"):
            file.unlink()
        self.connection = self._open(self.path, self.sync_settings)
        self.traces_pending = False

    def _overwrite(self, table: str, where: str, parameters: list[object]) -> None:
        """Sustituye un texto por relleno del mismo tamaño antes de borrar su fila.

        El motor sincronizado no limpia el espacio que libera al borrar: sin esto, el texto
        olvidado seguiría en el archivo y en las copias que se bajen de la nube.

        Args:
            table: Tabla con la columna `content`; siempre es un nombre fijo de este archivo.
                Ejemplo: `"memories"`.
            where: Condición de las filas, con marcadores `?`. Ejemplo: `"id = ?"`.
            parameters: Valores de los marcadores. Ejemplo: `[42]`.
        """
        self.connection.execute(
            f"UPDATE {table} SET content = "
            f"replace(hex(zeroblob(length(CAST(content AS BLOB)))), '00', 'x') WHERE {where}",
            parameters,
        )
