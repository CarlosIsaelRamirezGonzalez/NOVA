"""Fixtures compartidas: sustituyen a Claude y a ElevenLabs en todo el servidor."""

import pytest

from services.agents.llms_service import LLMService
from services.voice.tts_service import TTSService
from tests.helpers import FakeClaude, FakeVoice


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
