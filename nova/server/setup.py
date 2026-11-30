"""Arma los servicios de Nova según dónde corre: en la Mac todo, en la web solo lo que cabe ahí.

Las piezas que usan librerías de la Mac se importan solo al encenderlas, para que la versión web
no las necesite.
"""

from typing import TYPE_CHECKING

from anthropic import AsyncAnthropic

from config import Config
from nova.prompts.nova_prompts import NOVA_AVATAR_INSTRUCTIONS, NOVA_SYSTEM_PROMPT
from nova.server.presentation import PRESENTATION_DECK
from services.agents.agm import AgentManager
from services.agents.browser_service import BrowserAgent
from services.agents.llms_service import LLMService
from services.agents.report_service import ReportService
from services.agents.web_search_service import WebSearchService
from services.context.conversation_service import ConversationService
from services.context.memory_service import MemoryService
from services.context.memory_store import MemoryStore
from services.context.obsidian_vault import ObsidianVault
from services.context.search_index import DisabledSearchIndex, SearchIndex
from services.context.surroundings_service import SurroundingsService
from services.context.usage_service import UsageService
from services.context.visual_memory_service import VisualMemoryService
from services.schemas import ServerFeatures
from services.voice.tts_service import TTSService

if TYPE_CHECKING:
    from services.agents.presentation_service import PresentationService


def ambient_camera(config: Config, features: ServerFeatures) -> bool:
    """Decide si Nova mira por su cuenta.

    Args:
        config: Configuración de Nova.
        features: Piezas encendidas.

    Returns:
        Si da vistazos; solo tiene sentido en la Mac, donde oye el cuarto y vive todo el día.
    """
    return config.nova_ambient_camera and features.microphone


def build_agent(
    config: Config,
    features: ServerFeatures,
    store: MemoryStore,
    anthropic: AsyncAnthropic,
    usage: UsageService,
) -> AgentManager:
    """Arma el orquestador de los turnos con las herramientas que correspondan.

    Args:
        config: Configuración de Nova.
        features: Piezas encendidas.
        store: Memoria compartida.
        anthropic: Cliente de Claude.
        usage: Anota lo que cuesta cada llamada.

    Returns:
        El orquestador listo.
    """
    agent = AgentManager(
        ConversationService(NOVA_SYSTEM_PROMPT + NOVA_AVATAR_INSTRUCTIONS, store=store),
        LLMService(anthropic, usage),
        TTSService(config.elevenlabs_api_key, config.elevenlabs_voice_id, usage=usage),
        store=store,
    )
    agent.web_search = WebSearchService(anthropic, usage)
    # Solo se usa si Chrome está conectado: desde el panel de la extensión o prestado a la Mac.
    agent.browser = BrowserAgent(anthropic, usage)
    agent.visual = VisualMemoryService(store, agent.llm, agent.model)
    if features.desktop:
        from services.agents.writing_service import DesktopWriter

        agent.writer = DesktopWriter(agent.llm, agent.model)
    # Los reportes por correo solo se ofrecen si hay cuenta de Gmail. Siempre llegan a mí.
    if config.gmail_address and config.gmail_app_password:
        agent.reports = ReportService(
            anthropic,
            config.gmail_address,
            config.gmail_app_password,
            config.nova_email_to or config.gmail_address,
            usage,
        )
    # Las huellas quedan junto a la base local, pero fuera de ella: no se sincronizan con la nube.
    profiles = config.active_memory_path.parent
    if features.faces:
        from services.context.face_identity_service import FaceIdentityService

        agent.faces = FaceIdentityService(config.models_path / "face", profiles / "face_profile.npy")
    # Mi voz solo se reconoce en lo que oye el micrófono de la Mac.
    if features.microphone:
        from services.context.voice_identity_service import VoiceIdentityService

        agent.voices = VoiceIdentityService(config.models_path / "voice", profiles / "voice_profile.npy")
    if ambient_camera(config, features):
        agent.surroundings = SurroundingsService(agent.llm)
    return agent


def build_memory(config: Config, features: ServerFeatures, store: MemoryStore, agent: AgentManager) -> MemoryService:
    """Arma la memoria de largo plazo.

    Args:
        config: Configuración de Nova.
        features: Piezas encendidas.
        store: Base donde vive.
        agent: Aporta el modelo que extrae recuerdos y el estado de ánimo.

    Returns:
        La memoria, ya conectada al orquestador.
    """
    index: SearchIndex = DisabledSearchIndex()
    if features.semantic_search:
        from services.context.vector_index import VectorIndex

        index = VectorIndex(config.vector_path, config.models_path)
    memory = MemoryService(store, index, agent.llm, agent.emotional_state)
    if features.vault:
        memory.vault = ObsidianVault(config.vault_path)
    agent.memory = memory
    return memory


def build_presentation_talk(features: ServerFeatures, agent: AgentManager) -> "PresentationService | None":
    """Prepara "preséntate", solo en la Mac y si la presentación ya se generó.

    Args:
        features: Piezas encendidas.
        agent: Aporta el modelo y la voz.

    Returns:
        El servicio de la presentación, o `None` si no aplica.
    """
    if not features.desktop or not PRESENTATION_DECK.is_file():
        return None
    from services.agents.presentation_service import PresentationService

    return PresentationService(agent.llm, agent.tts, agent.model, PRESENTATION_DECK)
