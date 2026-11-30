"""El cronograma de Nova en cinco fases: hitos, cambio de arquitectura y un fallo documentado."""

from typing import NamedTuple

from presentation_deck.style import BLUE, CREAM, LILAC, SKY, Item


class Phase(NamedTuple):
    """Una fase del cronograma evolutivo."""

    number: int
    name: str
    span: str
    milestones: tuple[Item, ...]
    architecture: str
    lesson: str


PHASES: tuple[Phase, ...] = (
    Phase(
        1, "Fundamentos", "v0.1.0 – v0.3.0 · 10 jul – 4 nov 2026",
        (
            Item("v0.1.0", "Backend en Python que conversa por consola, con streaming y voz"),
            Item("v0.2.0", "Personaje en pixel art con emociones mezcladas; cámara y gestos"),
            Item("v0.2.0", "Memoria en SQLite, búsqueda por significado con Qdrant y bóveda de Obsidian"),
            Item("v0.3.0", "Cerebro en 3D: cada recuerdo es una neurona"),
        ),
        "De un script de consola a cliente-servidor: un servidor en Python y una interfaz React unidos "
        "por WebSocket. SQLite queda como fuente de la verdad; Qdrant y Obsidian son derivados que se "
        "reconstruyen.",
        "Siempre estaba neutra: el prompt se lo permitía. Las emociones existían, pero no se usaban.",
    ),
    Phase(
        2, "Voz y velocidad", "v0.4.0 – v0.6.0 · 5 nov 2026",
        (
            Item("v0.4.0", "Conversación continua y modelo sin razonamiento: de 10 s a cerca de 1 s"),
            Item("v0.5.0", "Claude Haiku 5.5 y ElevenLabs reemplazan a Grok y a la voz de xAI"),
            Item("v0.5.0", "Buscar, mirar y olvidar pasan a ser herramientas del modelo; vista de gastos"),
            Item("v0.6.0", "Memoria replicada en Turso cada 30 segundos"),
        ),
        "Respuesta en streaming con una tubería de voz: filtro de emociones, corte por oraciones y "
        "hasta cuatro frases en paralelo. Las capacidades se vuelven herramientas con esquema, y cada "
        "llamada registra su costo.",
        "Con etiquetas de texto decidía buscar 9 de 16 veces e inventaba precios. Como herramienta: "
        "16 de 16.",
    ),
    Phase(
        3, "Escritorio", "v0.7.0 – v0.17.0 · 5 – 6 nov 2026",
        (
            Item("v0.7.0", '"Oye Nova" con Vosk y Whisper; ventana flotante con Electron'),
            Item("v0.8.0", "Plática de corrido: 20 segundos sin repetir su nombre"),
            Item("v0.11.0", "Escribe en otras apps, sin enviar nunca"),
            Item("v0.12.0", "Mascota de escritorio: vuela, pasea y se oculta"),
            Item("v0.15.0", "Personaje fiel a su hoja: frente, lado y espalda"),
        ),
        "Tercer contenedor: Electron carga la interfaz y la conecta con macOS por IPC. El oído corre "
        "local, en un hilo aparte. Para teclear hay un redactor aislado, sin memoria ni herramientas, "
        "y el Enter se elimina en código.",
        "Solo con la frase exacta, 14 de 18 activaciones eran falsas. Con palabras parecidas: 1 a 2 "
        "de 18.",
    ),
    Phase(
        4, "Percepción e identidad", "v0.18.0 – v0.21.6 · 6 – 8 nov 2026",
        (
            Item("v0.18.0", "Mira solo cuando se le pide; cámara apagada por defecto"),
            Item("v0.19.0", "Memoria visual: observaciones con campos fijos, nunca fotos"),
            Item("v0.20.0", "Reconoce la cara de Carlos con InsightFace, dentro de la Mac"),
            Item("v0.21.0", "Saludos variados, despedida y respuestas más directas"),
            Item("v0.21.6", "Voz nueva, juvenil y de caricatura"),
        ),
        "Servicios de identidad y de contexto: las huellas de cara y de voz se guardan fuera de la "
        "base que se sincroniza. El esquema limita qué se puede guardar: lo que no tiene campo no "
        "existe.",
        "Decía mi nombre 16 veces en 20 respuestas. Con reglas de estilo y un filtro en código bajó "
        "a 0.",
    ),
    Phase(
        5, "Web y navegador", "v0.22.0 – hoy · 20 – 24 nov 2026",
        (
            Item("v0.22.0", "Nova en la web: FastAPI en Vercel, detrás de una contraseña"),
            Item("21 nov", "Servidor web separado en rutas, ajustes, sesión y adaptador"),
            Item("23 nov", "Extensión de Chrome y agente del navegador con Sonnet 5.5"),
            Item("23 nov", "Puente con la Mac; prepara el camino ante una necesidad"),
            Item("24 nov", "Se presenta sola ante un grupo"),
        ),
        "El mismo NovaServer corre en dos anfitriones y ServerFeatures decide qué se enciende. "
        "Aparece un segundo agente con su propio modelo; la extensión ejecuta sus acciones y aplica "
        "las reglas de seguridad.",
        "El agente fallaba al quinto paso con error 400: recortar el historial rompía la firma del "
        "razonamiento. Ahora el historial solo crece.",
    ),
)
PHASE_ACCENTS = (SKY, LILAC, CREAM, BLUE, SKY)
