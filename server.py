"""Arranca la Nova de la Mac: aiohttp en `127.0.0.1:8787`.

El servidor vive en `nova/server/`. Este archivo se queda en la raíz porque así lo arrancan
Electron (`desktop/main.cjs`) y `start.sh`.

Uso: `python server.py`
"""

from aiohttp import web

from nova.server import NovaServer
from nova.server.mac_app import HOST, PORT, create_app

__all__ = ["NovaServer", "create_app"]

if __name__ == "__main__":
    web.run_app(create_app(), host=HOST, port=PORT)
