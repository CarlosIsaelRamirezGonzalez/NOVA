"""Lo que se reconoce en código, sin preguntarle al modelo: una instrucción se puede ignorar, esto no.

Despedirme, pedirle que mire, presentarle a alguien, y las palabras que permiten ofrecer
herramientas delicadas (escribir en otra app, aprender mi cara) solo cuando las digo.
"""

import re
import unicodedata

# Los gestos llegan entre corchetes: son algo que Nova vio, no algo que yo haya dicho.
GESTURE_PREFIX = "["

# Solo se ofrece escribir si pido algo así en este mensaje. Lo que venga de una página o de una
# conversación vieja no debe poder ponerla a teclear.
# Cada verbo va con lo que se escribe: "pon música" o "termina de explicarme" no son escribir.
WRITE_REQUEST = re.compile(
    r"\b(escr[ií]b\w*|redact\w*|contest\w*|resp[oó]nd\w*(?:le|les|e)\b|d[ií]le|d[ií]les"
    r"|p[oó]n(?:le|lo|la)?\s+(?:que|en\s+el)\b"
    r"|(?:termin|acab|complet)\w*\s+(?:de\s+escribir|el\s+(?:mensaje|correo|texto)|la\s+frase)"
    r"|m[aá]nda(?:le|les)?\s+(?:un|el)\s+(?:mensaje|correo|whats\w*))",
    re.IGNORECASE,
)

# Estas no se dejan a criterio del modelo: con "Mira." a veces contestaba sin ver, y al presentarle a
# alguien saludaba sin mirar. Se reconocen aquí, y primero se toma la foto.
WAKE_PREFIX = re.compile(r"^\W*(?:(?:oye|hey)\s+)?(?:nova\b)?[\s,.:;!¡¿-]*", re.IGNORECASE)
DIRECT_LOOK = re.compile(
    r"^(?:voltea a ver|ven a ver|ve esto|ves esto|checa esto|qu[eé] ves"
    r"|m[ií]ra (?:esto|eso|aqu[ií]|ac[aá]|qui[eé]n|lo que))\b",
    re.IGNORECASE,
)
# "Mira, hoy me fue bien" es hablar, no pedirle que vea: tras "mira" solo vale una frase corta.
LOOK_MAX_WORDS = 6
LOOK_ONLY_WORD = re.compile(r"^m[ií]ra(?:me|le)?[\s.!?¡¿]*$", re.IGNORECASE)
INTRODUCTION = re.compile(
    r"\b(te presento|te (?:quiero|voy a) presentar|quiero que conozcas|conoce a|sal[uú]da(?:l[oa]|me a| a))\b"
    r"|^(?:[eé]l|ella|este|esta|ese|esa|estos|estas) (?:es|son) (?:mi|mis) "
    r"(?:mam|pap|herman|prim|t[ií][oa]|amig|novi|espos|hij|abuel|compa|jef|sobrin|cu[nñ]ad|suegr|vecin)",
    re.IGNORECASE,
)

# Despedirme de ella la oculta y termina la plática. Se compara sin acentos, porque Whisper a veces
# escribe "véte" o "bete".
FAREWELL_WORDS = (
    r"adios|bye|bai|nos vemos|hasta luego|hasta manana|hasta pronto|hasta la vista|chao|chau|ciao|"
    r"ya vete|vete(?!\s+(?:a|al|para|hacia|arriba|abajo)\b)|ya puedes irte|puedes irte|"
    # "No es todo" o "es todo lo que tengo" no son despedidas.
    r"(?<!no )(?:ya |eso |esto )?es todo(?!\s+(?:lo|la|el|los|las|que|un|una|mi|tu|su)\b)|"
    # "Me voy a bañar" tampoco: solo "me voy" a secas.
    r"ya estuvo|(?:ya )?me voy(?!\s+(?:a|al|para|de|con)\b)|buenas noches|cuidate"
)
FAREWELL_AT_START = re.compile(
    rf"^(?:(?:bueno|ok|okey|va|listo|gracias|muchas gracias)[\s,.!]*)*(?:{FAREWELL_WORDS})\b"
)
FAREWELL_ANYWHERE = re.compile(rf"\b(?:{FAREWELL_WORDS})\b")
FAREWELL_MAX_WORDS = 8
# En una frase muy corta, la despedida puede venir en cualquier parte: "ya olviden, ya vete".
FAREWELL_SHORT_WORDS = 5

# Si pido olvidar esto, se borra lo que Nova ha notado de cómo me veo.
VISUAL_FORGET = re.compile(
    r"(c[oó]mo me (?:visto|veo)|c[oó]mo (?:ando|vengo)|mi ropa|mi aspecto|memoria visual)",
    re.IGNORECASE,
)
# Aprender mi cara solo se ofrece si lo pido con esas palabras en este mensaje.
FACE_REQUEST = re.compile(
    r"(apr[eé]nd\w*|recuerd\w*|memoriz\w*|gu[aá]rd\w*|recon[oó]c\w*)\b.*\bmi (cara|rostro)\b|recon[oó]ceme"
    r"|\bmi (cara|rostro)\b.*\b(apr[eé]nd\w*|recuerd\w*|memoriz\w*|gu[aá]rd\w*)",
    re.IGNORECASE,
)
# Solo si piden olvidar la cara misma: "olvida lo que dije de mi cara de cansado" no la borra.
FACE_FORGET = re.compile(
    r"\b(?:olv[ií]d\w*|borr\w*|elimin\w*)\s+(?:de\s+)?mi\s+(?:cara|rostro)\b(?!\s+de\b)",
    re.IGNORECASE,
)

# Aprender mi voz solo se hace con la voz, en el servidor: estas frases nunca llegan al modelo como
# petición dicha. "¿Ya aprendiste mi voz?" no cuenta: es una pregunta, no un pedido.
VOICE_LEARN_VERB = (
    # Whisper no siempre escribe bien el verbo: "aprenete", "apriende", "aprende te". Se acepta
    # cualquier forma de aprender, memorizar o guardar, menos el pasado: "¿ya aprendiste mi voz?".
    r"(?:apr[eéií]\w*|memor[ií]z\w*|gu[aá]rd\w*)(?<!iste)(?<!aste)(?<!ó)"
)
VOICE_REQUEST = re.compile(
    rf"\b{VOICE_LEARN_VERB}\b.*\bmi voz\b|\bmi voz\b.*\b{VOICE_LEARN_VERB}\b",
    re.IGNORECASE,
)
VOICE_FORGET = re.compile(r"\bmi voz\b", re.IGNORECASE)


def is_gesture(text: str) -> bool:
    """Dice si el mensaje es un gesto que Nova vio, y no algo que yo dije o escribí.

    Args:
        text: Mensaje del turno. Ejemplo: `"[Carlos just gave you a thumbs up at the camera, ...]"`.

    Returns:
        Si es un gesto. Ejemplo: `True` si empieza con `[`.
    """
    return text.startswith(GESTURE_PREFIX)


def is_farewell(text: str) -> bool:
    """Decide si me estoy despidiendo de Nova.

    Args:
        text: Mensaje, posiblemente con su nombre. Ejemplo: `"gracias Nova, ya es todo"`.

    Returns:
        Si es una despedida corta; una pregunta nunca lo es, como "buenas noches, ¿cómo estás?".
        Ejemplo: `True` para `"buenas noches, Nova"`.
    """
    if "?" in text:
        return False
    plain = "".join(
        character
        for character in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(character) != "Mn"
    )
    plain = re.sub(r"\bbete\b", "vete", plain)
    # Su nombre puede ir en cualquier parte: "gracias Nova, ya es todo".
    message = re.sub(r"\bnova\b[\s,.!]*", "", plain).strip(" ,.!¡")
    words = len(message.split())
    if words <= FAREWELL_SHORT_WORDS and FAREWELL_ANYWHERE.search(message):
        return True
    return words <= FAREWELL_MAX_WORDS and bool(FAREWELL_AT_START.match(message))


def wants_to_look(text: str) -> bool:
    """Decide si pedí directamente que Nova mire, sin esperar lo que opine el modelo.

    Args:
        text: Mensaje, posiblemente con su nombre al inicio. Ejemplo: `"Nova, mírame"`.

    Returns:
        Si hay que tomar la foto de inmediato. Ejemplo: `True` para `"mírame"`.
    """
    message = WAKE_PREFIX.sub("", text, count=1).strip()
    if INTRODUCTION.search(message) or LOOK_ONLY_WORD.match(message):
        return True
    is_short = len(message.split()) <= LOOK_MAX_WORDS and "," not in message
    return is_short and bool(DIRECT_LOOK.match(message.lstrip("¿¡")))


def is_introduction(text: str) -> bool:
    """Decide si le estoy presentando a alguien.

    Args:
        text: Mensaje, posiblemente con su nombre al inicio. Ejemplo: `"Nova, te presento a Mia"`.

    Returns:
        Si debe saludar a quien aparece en la foto. Ejemplo: `True` para
        `"Nova, te presento a Mia"`.


    """
    return bool(INTRODUCTION.search(WAKE_PREFIX.sub("", text, count=1).strip()))
