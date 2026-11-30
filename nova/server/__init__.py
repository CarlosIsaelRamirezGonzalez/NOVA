"""El servidor de Nova, en piezas con una sola responsabilidad cada una.

`NovaServer` las junta; `mac_app` lo monta con aiohttp en la Mac y `web/app.py` con FastAPI en
Vercel.
"""

from nova.server.nova_server import NovaServer

__all__ = ["NovaServer"]
