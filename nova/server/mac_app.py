"""La puerta de la Mac: aiohttp en `127.0.0.1:8787`, para Electron, Vite y la extensión de Chrome.

Es la pareja de `web/app.py`, que hace lo mismo con FastAPI en Vercel. Las dos le pasan cada
conexión al mismo `NovaServer`.
"""

from collections.abc import AsyncIterator
from pathlib import Path

from aiohttp import WSMsgType, web

from config import Config
from nova.server.nova_server import NovaServer
from services.schemas import SessionStatus

HOST = "127.0.0.1"
PORT = 8787
HEARTBEAT_SECONDS = 30
# Sin esto, cualquier web abierta en el navegador podría usar tus claves.
ALLOWED_ORIGINS = frozenset(
    {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        f"http://localhost:{PORT}",
        f"http://{HOST}:{PORT}",
    }
)
# Solo la extensión de Nova puede prestarle el navegador a la Mac. Su ID sale de la llave pública
# que trae `extension/manifest.json`, así que no cambia aunque se cargue desde otra carpeta.
EXTENSION_ORIGIN = "chrome-extension://gieebikbceifemmialncelfoblikepbp"
# La interfaz ya compilada, para que la app de escritorio no dependa de Vite.
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


async def _text_messages(socket: web.WebSocketResponse) -> AsyncIterator[str]:
    """Entrega solo los mensajes de texto de un WebSocket de aiohttp.

    Args:
        socket: Conexión ya abierta.

    Yields:
        El contenido de cada mensaje de texto.
    """
    async for message in socket:
        if message.type == WSMsgType.TEXT:
            yield message.data


def create_app(server: NovaServer | None = None) -> web.Application:
    """Crea la aplicación de aiohttp con sus rutas.

    Args:
        server: Servidor ya armado; por omisión, uno con la configuración del `.env`.

    Returns:
        La aplicación lista para ejecutarse.
    """
    nova = server or NovaServer(Config())

    async def websocket(request: web.Request) -> web.WebSocketResponse:
        """Atiende una pantalla hasta que se cierra.

        Args:
            request: Petición de apertura del WebSocket.

        Returns:
            La respuesta WebSocket ya cerrada.

        Raises:
            web.HTTPForbidden: Si la conexión viene de otro origen.
        """
        if request.headers.get("Origin") not in ALLOWED_ORIGINS:
            raise web.HTTPForbidden(text="Origin not allowed")
        socket = web.WebSocketResponse(heartbeat=HEARTBEAT_SECONDS)
        await socket.prepare(request)
        await nova.serve(socket, _text_messages(socket))
        return socket

    async def browser_bridge(request: web.Request) -> web.WebSocketResponse:
        """Atiende el puente con el que la extensión de Chrome le presta el navegador a la Mac.

        Args:
            request: Petición de apertura del WebSocket.

        Returns:
            La respuesta WebSocket ya cerrada.

        Raises:
            web.HTTPForbidden: Si no la abre la extensión de Nova.
        """
        if request.headers.get("Origin") != EXTENSION_ORIGIN:
            raise web.HTTPForbidden(text="Origin not allowed")
        socket = web.WebSocketResponse(heartbeat=HEARTBEAT_SECONDS)
        await socket.prepare(request)
        await nova.browser.lend(socket, _text_messages(socket))
        return socket

    async def session(_request: web.Request) -> web.Response:
        """Le dice a la interfaz que en la Mac no hace falta contraseña.

        Args:
            _request: Petición del navegador.

        Returns:
            El estado de la sesión en JSON.
        """
        status = SessionStatus(required=False, authenticated=True)
        return web.json_response(text=status.model_dump_json())

    async def lifecycle(_app: web.Application) -> AsyncIterator[None]:
        """Arranca y apaga a Nova junto con la aplicación.

        Args:
            _app: Aplicación de aiohttp.

        Yields:
            El control mientras el servidor está en marcha.
        """
        await nova.start()
        yield
        await nova.stop()

    app = web.Application()
    app.router.add_get("/ws", websocket)
    app.router.add_get("/api/session", session)
    app.router.add_get("/browser", browser_bridge)

    # Sirve la interfaz compilada para la app de escritorio; en desarrollo la sirve Vite.
    if FRONTEND_DIST.is_dir():

        async def index(_request: web.Request) -> web.FileResponse:
            """Entrega la página principal.

            Args:
                _request: Petición del navegador.

            Returns:
                El archivo de la interfaz.
            """
            return web.FileResponse(FRONTEND_DIST / "index.html")

        app.router.add_get("/", index)
        app.router.add_static("/", FRONTEND_DIST)

    app.cleanup_ctx.append(lifecycle)
    return app
