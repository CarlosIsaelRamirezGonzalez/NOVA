"""Fixtures compartidas: Claude y ElevenLabs simulados, y servidores listos para conectarse."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from server import NovaServer
from services.agents.llms_service import LLMService
from services.schemas import ServerFeatures
from services.voice.tts_service import TTSService
from tests.helpers import (
    WEB_FEATURES,
    Connect,
    FakeClaude,
    FakeListening,
    FakeVoice,
    make_config,
    start_server,
)


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    """Sustituye a Claude en todo el servidor."""
    fake = FakeClaude()
    monkeypatch.setattr(LLMService, "stream_response", lambda _self, request: fake.stream_response(request))
    monkeypatch.setattr(LLMService, "complete", lambda _self, request: fake.complete(request))
    return fake


@pytest.fixture
def voice(monkeypatch: pytest.MonkeyPatch) -> FakeVoice:
    """Sustituye a ElevenLabs en todo el servidor."""
    fake = FakeVoice()
    monkeypatch.setattr(
        TTSService, "text_to_audio", lambda _self, session, text, index: fake.text_to_audio(session, text, index)
    )
    monkeypatch.setattr(TTSService, "quota", lambda _self, session: fake.quota(session))
    return fake


@pytest.fixture
async def nova(tmp_path: Path, claude: FakeClaude, voice: FakeVoice) -> AsyncIterator[Connect]:
    """Servidor como el de la web, sin micrófono, escritorio ni caras; da cómo abrir pantallas.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_photo_requested_by_claude0")`.
        claude: Claude simulado.
        voice: ElevenLabs simulado.
    """
    async for _, connect in start_server(NovaServer(make_config(tmp_path), WEB_FEATURES)):
        yield connect


@pytest.fixture
async def mac_nova(
    tmp_path: Path, claude: FakeClaude, voice: FakeVoice, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Connect, FakeListening]]:
    """Servidor con micrófono, como en la Mac, pero con el micrófono simulado.

    Args:
        tmp_path: Carpeta temporal de la prueba. Ejemplo:
            `Path(".../pytest-12/test_saying_nova_alone_gets_a_0")`.
        claude: Claude simulado.
        voice: ElevenLabs simulado.
        monkeypatch: Cambia el micrófono real por el simulado.
    """
    import services.voice.listening_service as listening_module

    FakeListening.instances.clear()
    monkeypatch.setattr(listening_module, "ListeningService", FakeListening)
    features = ServerFeatures(microphone=True, desktop=False, faces=False, semantic_search=False, vault=False)
    async for _, connect in start_server(NovaServer(make_config(tmp_path), features)):
        yield connect, FakeListening.instances[-1]
