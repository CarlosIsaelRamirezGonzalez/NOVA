"""Las vistas de arquitectura: contexto, contenedores, componentes, secuencia, protocolo, datos y despliegue."""

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

from presentation_deck.shapes import (
    add_arrow,
    add_card,
    add_line,
    add_node,
    add_table,
    add_text,
    add_viewpoint,
    new_slide,
)
from presentation_deck.style import (
    BLUE,
    CONTENT_WIDTH,
    CREAM,
    LABEL_FONT,
    LILAC,
    MARGIN,
    MUTED,
    PANEL,
    PANEL_STRONG,
    SKY,
    TEXT,
    Item,
    Row,
)


def build_context(deck: Presentation) -> None:
    """Vista de contexto: Nova y los sistemas con los que habla.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de contexto", "Nova y los sistemas que la rodean")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 1 · Inquietud: ¿con quién habla y qué datos cruzan el límite?")
    add_node(slide, 0.6, 3.25, 2.5, 1.1, "Carlos", "habla, escribe y se deja ver", SKY)
    add_card(slide, 4.6, 2.9, 3.3, 1.8, PANEL_STRONG, BLUE)
    add_text(slide, 4.6, 3.15, 3.3, 0.5, "Nova", 26, CREAM, True, align=PP_ALIGN.CENTER)
    add_text(
        slide, 4.8, 3.8, 2.9, 0.8, "servidor, interfaz, ventana de escritorio y extensión", 11.5, MUTED,
        align=PP_ALIGN.CENTER,
    )
    add_arrow(slide, 3.1, 3.8, 4.6, 3.8, both=True)
    add_text(slide, 3.1, 3.45, 1.5, 0.25, "voz · texto", 9.5, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    externals = (
        Item("Claude · Anthropic", "texto del turno, contexto y fotos pedidas"),
        Item("ElevenLabs", "solo el texto que va a decir"),
        Item("Turso", "réplica de la base de memoria"),
        Item("Gmail · SMTP", "reportes, solo a Carlos"),
    )
    for index, external in enumerate(externals):
        top = 1.95 + index * 1.08
        add_node(slide, 9.6, top, 3.13, 0.93, external.title, external.body, CREAM)
        add_arrow(slide, 7.9, 3.8, 9.6, top + 0.46)
    add_node(slide, 4.6, 1.85, 3.3, 0.8, "Chrome y páginas web", "lo que lee es información, no órdenes", LILAC)
    add_arrow(slide, 6.25, 2.9, 6.25, 2.65, LILAC, both=True)
    add_node(slide, 4.6, 4.95, 3.3, 0.8, "macOS", "micrófono, cámara, captura y tecleo", LILAC)
    add_arrow(slide, 6.25, 4.7, 6.25, 4.95, LILAC, both=True)
    add_card(slide, 0.6, 5.0, 3.6, 1.45, PANEL)
    add_text(
        slide, 0.8, 5.0, 3.2, 1.45,
        "Límite de confianza: solo el servidor conoce las claves, y no salen ni el audio, ni el video, "
        "ni las huellas.",
        12, TEXT, anchor=MSO_ANCHOR.MIDDLE,
    )


def build_architecture(deck: Presentation) -> None:
    """Diagrama general de piezas y conexiones.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de contenedores", "El servidor es el único que tiene las claves")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 2 · Inquietud: ¿qué procesos existen y por dónde se comunican?")

    # Oído: corre completo dentro de la Mac.
    add_node(slide, 0.6, 1.8, 2.3, 0.8, "Micrófono", "sounddevice · 16 kHz")
    add_node(slide, 0.6, 3.0, 2.3, 0.8, "Vosk", 'solo detecta "Oye Nova"')
    add_node(slide, 0.6, 4.2, 2.3, 0.8, "Whisper", "transcribe en la Mac")
    add_arrow(slide, 1.75, 2.6, 1.75, 3.0)
    add_arrow(slide, 1.75, 3.8, 1.75, 4.2)

    # Lo que se ve.
    add_node(slide, 3.5, 1.8, 2.5, 1.0, "Interfaz React", "Canvas, Web Audio, MediaPipe, three.js", LILAC)
    add_node(slide, 3.5, 3.1, 2.5, 0.8, "Electron", "ventana flotante · IPC", LILAC)
    add_node(slide, 3.5, 4.2, 2.5, 0.8, "Extensión de Chrome", "panel y service worker", LILAC)
    add_arrow(slide, 4.75, 3.1, 4.75, 2.8, LILAC)

    # Servidor.
    add_card(slide, 6.75, 1.8, 2.85, 3.2, PANEL_STRONG, BLUE)
    add_text(slide, 6.95, 1.92, 2.5, 0.3, "Servidor · NovaServer", 14, CREAM, True)
    add_text(slide, 6.95, 2.24, 2.5, 0.3, "aiohttp en la Mac · FastAPI en Vercel", 10, MUTED)
    add_text(
        slide, 6.95, 2.68, 2.5, 2.3,
        "AgentManager\nFiltros de emoción y nombre\nChunkingService\nSpeechPipeline\nBrowserAgent\n"
        "MemoryService\nUsageService",
        12, TEXT, spacing=1.2,
    )
    add_arrow(slide, 2.9, 4.6, 3.3, 5.25)
    add_arrow(slide, 3.3, 5.25, 6.95, 5.25)
    add_arrow(slide, 6.95, 5.25, 6.95, 5.0)
    add_arrow(slide, 6.0, 2.3, 6.75, 2.3, both=True)
    add_text(slide, 6.0, 2.0, 0.75, 0.25, "/ws", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_arrow(slide, 6.0, 4.6, 6.75, 4.6, both=True)
    add_text(slide, 5.95, 4.3, 0.85, 0.25, "/browser", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)

    # Servicios externos.
    add_node(slide, 10.35, 1.8, 2.38, 0.9, "Claude Haiku 5.5", "conversación y memoria", CREAM)
    add_node(slide, 10.35, 2.95, 2.38, 0.9, "Claude Sonnet 5.5", "navegador y reportes", CREAM)
    add_node(slide, 10.35, 4.1, 2.38, 0.9, "ElevenLabs", "voz, frase por frase", CREAM)
    for y in (2.25, 3.4, 4.55):
        add_arrow(slide, 9.6, y, 10.35, y, both=True)

    # Lo que guarda y lo que toca.
    add_text(slide, 0.6, 5.5, 4, 0.25, "MEMORIA Y SISTEMA", 10, LILAC, font=LABEL_FONT)
    add_node(slide, 0.6, 5.85, 2.75, 0.85, "SQLite", "fuente de la verdad", SKY, PANEL)
    add_node(slide, 3.75, 5.85, 2.0, 0.85, "Turso", "copia cada 30 s", SKY, PANEL)
    add_node(slide, 6.1, 5.85, 2.0, 0.85, "Qdrant", "busca por significado", SKY, PANEL)
    add_node(slide, 8.4, 5.85, 2.0, 0.85, "Obsidian", "bóveda para leerla", SKY, PANEL)
    add_node(slide, 10.7, 5.85, 2.03, 0.85, "macOS", "captura y tecleo", SKY, PANEL)
    add_arrow(slide, 3.35, 6.28, 3.75, 6.28, both=True)


def build_components(deck: Presentation) -> None:
    """Vista de componentes: capas del servidor.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de componentes", "El servidor por capas")
    add_viewpoint(slide, "ISO 42010 · C4 nivel 3 · Inquietud: ¿qué responsabilidad tiene cada módulo y de quién depende?")
    layers = (
        Item("Transporte", "server.py (aiohttp) · web/app.py (FastAPI) · socket_adapter · session"),
        Item("Orquestación", "AgentManager · BrowserAgent · ReportService · DesktopWriter · WebSearchService · PresentationService"),
        Item("Tubería de respuesta", "EmotionTagFilter · NameFilter · ChunkingService · SpeechPipeline"),
        Item("Contexto y memoria", "MemoryService · MemoryStore · VectorIndex · EmotionalState · VisualMemory · FaceIdentity · VoiceIdentity"),
        Item("Periferia", "LLMService · TTSService · ListeningService · SoundEventService · mac_desktop"),
    )
    width = 10.2
    for index, layer in enumerate(layers):
        top = 1.9 + index * 0.9
        add_card(slide, MARGIN, top, width, 0.78, PANEL_STRONG if index % 2 == 0 else PANEL)
        add_text(slide, MARGIN + 0.2, top, 2.4, 0.78, layer.title.upper(), 11, LILAC, font=LABEL_FONT, anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, MARGIN + 2.7, top, width - 2.9, 0.78, layer.body, 12.5, TEXT, anchor=MSO_ANCHOR.MIDDLE)
        if index < len(layers) - 1:
            add_arrow(slide, MARGIN + 1.2, top + 0.78, MARGIN + 1.2, top + 0.9)
    add_card(slide, 11.0, 1.9, 1.733, 4.38, PANEL, BLUE)
    add_text(
        slide, 11.1, 1.9, 1.533, 4.38, "schemas.py\n\n106 modelos Pydantic\n\ntransversal a todas las capas",
        12, CREAM, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(
        slide, MARGIN, 6.5, CONTENT_WIDTH, 0.3,
        "Las dependencias van hacia abajo: la orquestación recibe funciones para enviar, y no conoce el WebSocket.",
        12, MUTED,
    )


def build_sequence(deck: Presentation) -> None:
    """Vista dinámica: secuencia de un turno por voz.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista dinámica", "Secuencia de un turno por voz")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿en qué orden colaboran las piezas y dónde se va el tiempo?")
    lifelines = (("Carlos", 1.6), ("Interfaz", 4.1), ("Servidor", 6.67), ("Claude", 9.25), ("ElevenLabs", 11.75))
    for name, center in lifelines:
        add_node(slide, center - 0.95, 1.85, 1.9, 0.5, name, accent=CREAM if name == "Servidor" else SKY)
        add_line(slide, center, 2.35, center, 6.55)
    messages = (
        (0, 2, '"Oye Nova…" · Vosk despierta, Whisper transcribe'),
        (2, 1, "heard"),
        (2, 3, "contexto y recuerdos"),
        (3, 2, "texto en streaming"),
        (2, 1, "emotion · token"),
        (2, 4, "oración completa"),
        (4, 2, "MP3"),
        (2, 1, "audio binario, en orden"),
        (1, 0, "voz y animación"),
    )
    for index, (source, target, label) in enumerate(messages):
        y = 2.85 + index * 0.44
        x1, x2 = lifelines[source][1], lifelines[target][1]
        add_arrow(slide, x1, y, x2, y, LILAC if x2 < x1 else BLUE)
        add_text(
            slide, min(x1, x2), y - 0.24, abs(x2 - x1), 0.22, label, 9.5, TEXT, font=LABEL_FONT,
            align=PP_ALIGN.CENTER,
        )
    add_text(
        slide, MARGIN, 6.7, CONTENT_WIDTH, 0.3,
        "Los pasos de Claude y ElevenLabs se traslapan: la voz de la primera oración sale mientras Claude sigue escribiendo.",
        11.5, MUTED,
    )


def build_protocol(deck: Presentation) -> None:
    """Mensajes del WebSocket.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Interfaces y contratos", "Todo viaja por un solo WebSocket")
    column = 5.85
    add_card(slide, MARGIN, 1.75, column, 4.25)
    add_text(slide, MARGIN + 0.25, 1.92, 5, 0.3, "LA INTERFAZ MANDA", 11, LILAC, font=LABEL_FONT)
    add_text(
        slide, MARGIN + 0.25, 2.35, 1.9, 3.5,
        "chat\nphoto\nbrowser_result\nauth\ngesture\ninterrupt\nmic_gate\nbrain · usage",
        14, SKY, font=LABEL_FONT, spacing=1.62,
    )
    add_text(
        slide, MARGIN + 2.3, 2.35, 3.4, 3.5,
        "Un mensaje escrito\nLa foto que pidió el servidor\nQué pasó en el navegador\nToken de la extensión\n"
        "Gesto de la mano\nCortarla mientras habla\nMicrófono\nDatos de cada vista",
        14.5, TEXT, spacing=1.5,
    )
    right = MARGIN + column + 0.433
    add_card(slide, right, 1.75, column, 4.25)
    add_text(slide, right + 0.25, 1.92, 5, 0.3, "EL SERVIDOR MANDA", 11, LILAC, font=LABEL_FONT)
    add_text(
        slide, right + 0.25, 2.35, 2.1, 3.5,
        "token\nemotion\nbinario\nphoto_request\nbrowser_action\nmove\nrecall · brain\ndone · error",
        14, CREAM, font=LABEL_FONT, spacing=1.62,
    )
    add_text(
        slide, right + 2.45, 2.35, 3.25, 3.5,
        "Texto, conforme llega\nMezcla de emociones\nEl MP3 de cada frase\nPide una foto\n"
        "Pide una acción a Chrome\nA dónde volar\nRecuerdos encendidos\nFin del turno",
        14.5, TEXT, spacing=1.5,
    )
    add_text(
        slide, MARGIN, 6.2, CONTENT_WIDTH, 0.7,
        "Contrato: 26 eventos del servidor y 14 peticiones del cliente, cada uno un modelo de Pydantic "
        "en una unión discriminada por el campo type. La voz viaja como binario. Lo que no valida, "
        "se rechaza.",
        12.5, MUTED,
    )


def build_data(deck: Presentation) -> None:
    """Vista de datos: qué se guarda y dónde.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de datos", "Una fuente de la verdad y sus derivados")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿qué se guarda, dónde vive y qué puede salir de la Mac?")
    add_table(
        slide,
        Row("Almacén", "Qué guarda", "Regla"),
        (
            Row("SQLite · messages", "Historial de la conversación", "Fuente de la verdad"),
            Row("SQLite · memories", "Recuerdos con importancia y emoción", "Se extraen al cerrar cada turno"),
            Row("SQLite · mood", "Estado de ánimo", "Persiste y se desvanece con el tiempo"),
            Row("SQLite · visual_observations", "Observaciones con campos fijos", "Nunca fotos"),
            Row("SQLite · api_usage", "Tokens, búsquedas y caracteres de voz", "Por propósito de cada llamada"),
            Row("Qdrant y Obsidian", "Vectores, y notas para leer la memoria", "Derivados: se reconstruyen"),
            Row("Turso", "Réplica de la base", "Cada 30 s; la web usa otra base"),
            Row("Archivos locales", "Huellas de cara y de voz", "Fuera de la base: no suben a la nube"),
        ),
        widths=(3.7, 4.6, 4.033), top=1.85, row_height=0.54,
    )


def build_deployment(deck: Presentation) -> None:
    """Vista de despliegue: dónde corre cada pieza.

    Args:
        deck: Presentación.
    """
    slide = new_slide(deck, "Arquitectura · Vista de despliegue", "Un núcleo, tres anfitriones")
    add_viewpoint(slide, "ISO 42010 · Inquietud: ¿en qué máquina corre cada pieza y cómo se conectan?")
    nodes = (
        Item("MacBook", "Electron: ventana flotante\n\nserver.py con aiohttp en 127.0.0.1:8787\n\nModelos locales: Vosk, Whisper, InsightFace\n\ndata/: SQLite, Qdrant, huellas"),
        Item("Chrome", "Extensión Manifest V3\n\nPanel lateral: la interfaz de React\n\nService worker: ejecuta las acciones del navegador\n\nID fijo por su llave pública"),
        Item("Vercel", "Función de Python: web/app.py con FastAPI\n\nInterfaz compilada como estático\n\nCopia de la base en /tmp\n\nCorta la conexión a los 300 s"),
    )
    width, gap = 3.45, 0.89
    for index, node in enumerate(nodes):
        left = MARGIN + index * (width + gap)
        add_card(slide, left, 1.9, width, 3.75, PANEL_STRONG if index == 1 else PANEL)
        add_text(slide, left + 0.2, 2.05, width - 0.4, 0.35, node.title, 17, (SKY, LILAC, CREAM)[index], True)
        add_text(slide, left + 0.2, 2.55, width - 0.4, 3.0, node.body, 12, TEXT)
    add_arrow(slide, MARGIN + width, 3.6, MARGIN + width + gap, 3.6, both=True)
    add_text(slide, MARGIN + width, 3.0, gap, 0.5, "ws local\n/browser", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_arrow(slide, MARGIN + 2 * width + gap, 3.6, MARGIN + 2 * (width + gap), 3.6, both=True)
    add_text(slide, MARGIN + 2 * width + gap, 3.0, gap, 0.5, "wss\n+ token", 9, MUTED, font=LABEL_FONT, align=PP_ALIGN.CENTER)
    add_card(slide, MARGIN, 5.85, CONTENT_WIDTH, 0.85, PANEL_STRONG)
    add_text(
        slide, MARGIN + 0.3, 5.85, CONTENT_WIDTH - 0.6, 0.85,
        "ServerFeatures decide qué se enciende: micrófono, escritorio, caras, búsqueda por significado y "
        "Obsidian solo existen en la Mac.",
        13, TEXT, anchor=MSO_ANCHOR.MIDDLE,
    )
