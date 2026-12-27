"""El emparejamiento entre la extensión de Chrome y la Nova de la Mac."""

from collections.abc import AsyncIterator
from pathlib import Path

from nova.server.bridge_pairing import load_or_create_token, new_nonce, proof_matches, sign
from nova.server.browser import BrowserRemote
from services.schemas import BridgeHello, BridgeProof

TOKEN = "Qm9va3MtYXJlLWZ1bi1hbmQtc2FmZS0x"


class RecordingSocket:
    """Conexión falsa que guarda lo que le manda el servidor.

    Attributes:
        sent: Mensajes enviados, en orden.
        closed: Si ya se cerró.
    """

    def __init__(self) -> None:
        """Empieza sin mensajes."""
        self.sent: list[str] = []
        self.closed = False

    async def send_str(self, data: str) -> None:
        """Guarda un mensaje.

        Args:
            data: El mensaje en JSON. Ejemplo:
                `'{"type":"hello","nonce":"9f2c...","proof":"5d0e..."}'`.
        """
        self.sent.append(data)


async def extension(
    socket: RecordingSocket, remote: BrowserRemote, token: str, seen: list[bool]
) -> AsyncIterator[str]:
    """Hace de extensión: saluda, revisa la firma de la Mac y firma su número.

    Args:
        socket: Conexión por donde contesta la Mac.
        remote: Puente del servidor, para ver si ya prestó el navegador.
        token: Código que tiene la extensión. Ejemplo: `"Qm9va3MtYXJlLWZ1bi1hbmQtc2FmZS0x"`.
        seen: Aquí se anota si la Mac firmó bien y si el navegador quedó prestado.

    Yields:
        Los mensajes de la extensión, en JSON.
    """
    own_nonce = new_nonce()
    yield BridgeHello(nonce=own_nonce).model_dump_json()
    reply = BridgeHello.model_validate_json(socket.sent[-1])
    seen.append(proof_matches(token, "server", own_nonce, reply.proof or ""))
    yield BridgeProof(proof=sign(token, "extension", reply.nonce)).model_dump_json()
    seen.append(remote.lent() is socket)


async def test_paired_extension_lends_the_browser() -> None:
    """Con el mismo código, cada lado prueba quién es y el navegador queda prestado."""
    socket, remote, seen = RecordingSocket(), BrowserRemote(TOKEN), []
    await remote.lend(socket, extension(socket, remote, TOKEN, seen))
    assert seen == [True, True]
    assert remote.lent() is None


async def test_wrong_code_is_rejected() -> None:
    """Con otro código, la Mac no presta el navegador y la extensión nota la firma mala."""
    socket, remote, seen = RecordingSocket(), BrowserRemote(TOKEN), []
    await remote.lend(socket, extension(socket, remote, "otro-codigo-cualquiera-de-32-car", seen))
    assert seen == [False]


async def test_without_code_the_bridge_stays_closed() -> None:
    """Sin código en el servidor, como en la web, el puente nunca se abre."""
    socket, remote, seen = RecordingSocket(), BrowserRemote(None), []
    await remote.lend(socket, extension(socket, remote, TOKEN, seen))
    assert seen == [] and socket.sent == []


def test_code_is_created_once_and_private(tmp_path: Path) -> None:
    """El código se crea una vez, se reutiliza y solo lo puede leer tu usuario.

    Args:
        tmp_path: Carpeta temporal de pytest. Ejemplo:
            `Path("/tmp/pytest-0/test_code_is_created0")`.
    """
    first = load_or_create_token(tmp_path)
    assert load_or_create_token(tmp_path) == first
    assert len(first) == 32
    assert (tmp_path / "browser_bridge_token").stat().st_mode & 0o777 == 0o600
