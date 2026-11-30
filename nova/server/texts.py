"""Frases fijas del servidor: lo que Nova dice o muestra sin pasar por el modelo, y notas para él.

Lo que lee el usuario va en español; las notas para el modelo, en inglés como el resto del prompt.
"""

# Lo que dice si la llamo sin pedir nada; cambia para que no suene a máquina, y no usa mi nombre.
GREETINGS = (
    "¿Qué pasó?",
    "Hola, ¿qué tal?",
    "Aquí estoy.",
    "Te escucho.",
    "Dime.",
    "¿Qué onda?",
    "Hola, aquí ando.",
    "Hola, ¿cómo te puedo ayudar?",
)

TURN_FAILED_MESSAGE = "No pude responder. Revisa los registros del servidor."
INVALID_MESSAGE = "Mensaje vacío o demasiado largo."
BUSY_MESSAGE = "Sigo respondiendo el turno anterior."

# Para aprender mi voz. Lo dice sin pasar por el modelo: es inmediato y nada de lo que digo para
# aprenderla se guarda.
VOICE_ENROLL_START = "Va. Ahora dime dos o tres frases, lo que quieras, como si platicáramos."
VOICE_ENROLL_MORE = "Tantito más. Dime otra frase."
VOICE_ENROLLED = "Listo, ya me aprendí tu voz. Se queda solo en esta Mac."
VOICE_ENROLL_SHORT = "No te oí lo suficiente. Pídemelo otra vez cuando quieras."
VOICE_ENROLL_UNAVAILABLE = (
    "Todavía no tengo el modelo de voces. Corre el script download_voice_model.py y reiníciame."
)

PRESENTATION_OPENING = "¡Va! Denme un segundo, abro mi presentación."

# Notas para el modelo.
VOICE_LEARNED_NOTE = (
    "You just learned Carlos's voice from {seconds} seconds of speech. It stays on this computer. "
    "From now on, a local check tells you whether a spoken request sounds like him."
)
SPOKE_ON_OWN_NOTE = "You glanced at Carlos's camera on your own ({reason}) and spoke up."
REPORT_SENT_NOTE = "The email report \"{subject}\" reached Carlos's inbox."
REPORT_FAILED_NOTE = "The email report you were preparing failed and was not sent. Tell him if he asks."
BROWSER_NO_RESPONSE = "The browser did not respond. The extension may have been closed."
