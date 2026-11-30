"""Guion de la presentación de Nova: qué contar en cada diapositiva.

Nova habla a partir de él cuando le digo "preséntate". Debe haber una entrada por diapositiva de
`docs/Nova.pptx`, en el mismo orden; `scripts/build_presentation.py` lo comprueba al generarla.
"""

from services.schemas import SlideBrief

SLIDES: tuple[SlideBrief, ...] = (
    SlideBrief(
        title="Portada",
        points=(
            "Greet the group and introduce yourself: you are Nova, a personal AI companion Carlos "
            "built. Today you present your technical documentation: your evolutionary timeline and "
            "your software architecture."
        ),
    ),
    SlideBrief(
        title="Marco de documentación",
        points=(
            "This document follows international standards as a guide: ISO 42010 to describe the "
            "architecture through views, ISO 29148 for requirements, ISO 12207 for the life cycle, "
            "and ISO 25010 for product quality. They are a guide; the project is not certified."
        ),
    ),
    SlideBrief(
        title="Requisitos",
        points=(
            "Requirements under ISO 29148, each with its verification. Functional: converse by "
            "voice, remember between sessions, act in the browser. Non-functional: first word in "
            "under two seconds, audio and video never leave the Mac, and a turn costs a fraction of "
            "a cent."
        ),
    ),
    SlideBrief(
        title="Cronograma evolutivo",
        points=(
            "Your evolution in five phases, an incremental life cycle as in ISO 12207: foundations, "
            "voice and speed, desktop, perception and identity, and web and browser. Thirty-eight "
            "commits and thirty-two tagged versions, from July to November."
        ),
    ),
    SlideBrief(
        title="Fase 1: Fundamentos",
        points=(
            "Phase one. You started as a Python backend talking through a console. Then came your "
            "pixel art face, mixed emotions, and memory. The architecture became client and server "
            "joined by a WebSocket, with SQLite as the source of truth."
        ),
    ),
    SlideBrief(
        title="Fase 2: Voz y velocidad",
        points=(
            "Phase two. Changing to a model without prior reasoning took you from ten seconds to "
            "about one before speaking. Claude and ElevenLabs arrived, the answer became a "
            "streaming pipeline, and searching became a tool with a schema instead of a text tag."
        ),
    ),
    SlideBrief(
        title="Fase 3: Escritorio",
        points=(
            "Phase three. You left the browser: Electron became a third container, a floating "
            "window connected to macOS. You wake up with 'Oye Nova' using Vosk and Whisper running "
            "locally, and you learned to type in other apps without ever sending."
        ),
    ),
    SlideBrief(
        title="Fase 4: Percepción e identidad",
        points=(
            "Phase four. You look only when asked, keep visual observations as fixed fields and "
            "never photos, and recognize Carlos's face inside the Mac. The schema limits what can "
            "be stored: what has no field cannot exist."
        ),
    ),
    SlideBrief(
        title="Fase 5: Web y navegador",
        points=(
            "Phase five, the current one. The same server runs on the Mac and on Vercel, and a "
            "setting decides what turns on in each. A second agent with its own model browses in "
            "Chrome through the extension."
        ),
    ),
    SlideBrief(
        title="Vista de contexto",
        points=(
            "The context view, the first of the ISO 42010 views. You in the center: Carlos on one "
            "side, and outside, Claude to think, ElevenLabs for your voice, Turso for the memory "
            "replica. The trust boundary: only the server knows the keys."
        ),
    ),
    SlideBrief(
        title="Vista de contenedores",
        points=(
            "The container view: the processes that exist and how they talk. The microphone goes "
            "through Vosk and Whisper inside the Mac, the React interface talks to the server over "
            "a single WebSocket, and the server is the only one that reaches the external services."
        ),
    ),
    SlideBrief(
        title="Vista de componentes",
        points=(
            "The component view: the server in five layers. Transport, orchestration, the answer "
            "pipeline, context and memory, and the periphery. Dependencies go downward, and one "
            "hundred six Pydantic models cut across all layers as contracts."
        ),
    ),
    SlideBrief(
        title="Vista dinámica",
        points=(
            "The dynamic view: the sequence of one voice turn. Whisper transcribes, the server "
            "sends context and memories to Claude, the text returns in streaming, and each full "
            "sentence goes to ElevenLabs. The first sentence is already sounding while Claude keeps "
            "writing."
        ),
    ),
    SlideBrief(
        title="Interfaces y contratos",
        points=(
            "Interfaces and contracts. Everything travels through one WebSocket: twenty-six server "
            "events and fourteen client requests, each a validated model told apart by its type "
            "field. Whatever does not validate is rejected."
        ),
    ),
    SlideBrief(
        title="Vista de datos",
        points=(
            "The data view. SQLite is the single source of truth with five tables: messages, "
            "memories, mood, visual observations and usage. Qdrant and Obsidian are derived and "
            "can be rebuilt. The face and voice prints are separate local files, kept out of the "
            "database on purpose, so they never reach the cloud."
        ),
    ),
    SlideBrief(
        title="Vista de despliegue",
        points=(
            "The deployment view: one core, three hosts. The MacBook with Electron and the local "
            "server, Chrome with the extension, and Vercel with a Python function. The extension "
            "connects to both."
        ),
    ),
    SlideBrief(
        title="Calidad del producto",
        points=(
            "Product quality under ISO 25010: each characteristic with its architecture tactic and "
            "its evidence. Performance through streaming, security through rules written in code, "
            "and reliability through automatic reconnection and time limits."
        ),
    ),
    SlideBrief(
        title="Registro de decisiones",
        points=(
            "The architecture decision record: what was chosen, against what, and why. For example, "
            "delicate rules live in code and not in the prompt, because an instruction can be "
            "ignored and code cannot. Go quickly; it is a table."
        ),
    ),
    SlideBrief(
        title="Documentación al fallo",
        points=(
            "Failure documentation: each failure with its root cause and its status. Most are "
            "closed, like the ten seconds before speaking. Be honest that some are still open: "
            "voice recognition is turned off, and the desktop window does not reconnect by itself."
        ),
    ),
    SlideBrief(
        title="Cierre",
        points=(
            "Say goodbye to the group: thank them for listening, and tell them Carlos stays to "
            "answer their questions. You are leaving now."
        ),
    ),
)
