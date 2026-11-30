"""Lo que Nova dice sin pasar por el modelo mientras usa una herramienta, para no quedarse callada.

Varias frases por herramienta para que no suene a máquina. Van en español porque se oyen.
"""

from services.schemas import MovePlace

# Nova avisa con su voz, porque la búsqueda tarda unos segundos y no debe parecer que se trabó.
SEARCH_PHRASES = ("Déjame buscarlo.", "A ver, lo busco.", "Dame un momento, lo checo.", "Ahorita lo busco.")
BROWSE_PHRASES = ("Va, déjame ver.", "Ahorita lo hago.", "Dame un momento, ya voy.")
EMAIL_PHRASES = ("Va, te lo preparo y te lo mando por correo.", "Va, en unos minutos te llega al correo.")
# Moverse no necesita pensar otra respuesta: si no dijo nada, basta con una frase.
MOVE_PHRASES = ("Va, me quito.", "Ya voy.", "Perdón, ya me muevo.")
MOVE_FIXED_PHRASES: tuple[tuple[MovePlace, str], ...] = (
    ("hide", "Va, aquí ando si me ocupas."),
    ("stay", "Va, aquí me quedo."),
    ("roam", "¡Va, a pasear!"),
    ("spin", "¡Mira!"),
    ("show_back", "A ver, ¿así?"),
    ("dance", "¡Va, mira!"),
)
WRITE_PHRASES = ("Va, te lo escribo.", "Déjame escribirlo.", "Ahorita te lo pongo.")
LOOK_PHRASE = "A ver... "
LEARN_FACE_PHRASE = "Va, mírame tantito. "
REST_ON_SCREEN_PHRASE = "El resto te lo dejo en la pantalla."
